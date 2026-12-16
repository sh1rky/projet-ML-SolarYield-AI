"use strict";

const DEFAULT_API_BASE_URL = "http://127.0.0.1:5000";
const apiOverride = new URLSearchParams(window.location.search).get("api");
const API_BASE_URL = (apiOverride || DEFAULT_API_BASE_URL).replace(/\/+$/, "");
const RATED_CAPACITY_KW = 5.0;
const GAUGE_RADIUS = 86;
const GAUGE_CIRCUMFERENCE = 2 * Math.PI * GAUGE_RADIUS;
const REQUEST_TIMEOUT_MS = 7000;
const DEBOUNCE_MS = 350;

const FIELDS = [
  {
    key: "solar_irradiation",
    label: "solar irradiation",
    digits: 0,
    suffix: "W/m²",
  },
  {
    key: "ambient_temperature",
    label: "ambient temperature",
    digits: 1,
    suffix: "°C",
  },
  {
    key: "module_temperature",
    label: "module temperature",
    digits: 1,
    suffix: "°C",
  },
  {
    key: "humidity",
    label: "humidity",
    digits: 0,
    suffix: "%",
  },
  {
    key: "hour_of_day",
    label: "hour of day",
    digits: 0,
    suffix: "",
  },
];

const DEFAULTS = {
  solar_irradiation: 850,
  ambient_temperature: 27.5,
  module_temperature: 48,
  humidity: 40,
  hour_of_day: 12,
};

const PRESETS = {
  peak: {
    solar_irradiation: 1000,
    ambient_temperature: 28,
    module_temperature: 52,
    humidity: 35,
    hour_of_day: 12,
  },
  cloudy: {
    solar_irradiation: 250,
    ambient_temperature: 18,
    module_temperature: 22,
    humidity: 78,
    hour_of_day: 8,
  },
  heatwave: {
    solar_irradiation: 980,
    ambient_temperature: 42,
    module_temperature: 70,
    humidity: 22,
    hour_of_day: 14,
  },
  night: {
    solar_irradiation: 0,
    ambient_temperature: 17,
    module_temperature: 14,
    humidity: 82,
    hour_of_day: 23,
  },
};

const STATUS_MODIFIERS = {
  excellent: "excellent",
  good: "good",
  moderate: "moderate",
  low: "low",
  "no generation": "none",
};

const elements = {
  form: document.getElementById("predictForm"),
  predictButton: document.getElementById("predictButton"),
  defaultButton: document.getElementById("defaultButton"),
  resetButton: document.getElementById("resetButton"),
  retryButton: document.getElementById("retryButton"),
  apiStatus: document.getElementById("apiStatus"),
  apiStatusText: document.getElementById("apiStatusText"),
  modelChip: document.getElementById("modelChip"),
  powerValue: document.getElementById("powerValue"),
  gaugeProgress: document.getElementById("gaugeProgress"),
  efficiencyBadge: document.getElementById("efficiencyBadge"),
  resultContext: document.getElementById("resultContext"),
  homesValue: document.getElementById("homesValue"),
  ratioValue: document.getElementById("ratioValue"),
  capacityValue: document.getElementById("capacityValue"),
  lastUpdated: document.getElementById("lastUpdated"),
  errorBanner: document.getElementById("errorBanner"),
  errorTitle: document.getElementById("errorTitle"),
  errorMessage: document.getElementById("errorMessage"),
  resultCard: document.getElementById("resultCard"),
  resultContent: document.getElementById("resultContent"),
  footerModel: document.getElementById("footerModel"),
  footerApi: document.getElementById("footerApi"),
  liveAnnouncement: document.getElementById("liveAnnouncement"),
  presetButtons: Array.from(document.querySelectorAll("[data-preset]")),
};

const inputs = Object.fromEntries(
  FIELDS.map((field) => [
    field.key,
    document.getElementById(field.key),
  ]),
);

let requestSequence = 0;
let activeController = null;
let debounceTimer = null;
let capacityKw = RATED_CAPACITY_KW;

class ApiError extends Error {
  constructor(message, status, payload) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.payload = payload;
  }
}

function clamp(value, minimum, maximum) {
  return Math.min(Math.max(value, minimum), maximum);
}

function formatNumber(value, digits) {
  return new Intl.NumberFormat("en-US", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value);
}

function formatHour(hour) {
  return `${String(Number(hour)).padStart(2, "0")}:00`;
}

function getFieldValue(field) {
  return Number(inputs[field.key].value);
}

function getReadoutText(field) {
  const value = getFieldValue(field);
  if (field.key === "hour_of_day") {
    return formatHour(value);
  }
  return formatNumber(value, field.digits);
}

function updateReadout(field) {
  const readout = document.querySelector(
    `[data-readout="${field.key}"]`,
  );
  if (readout) {
    readout.textContent = getReadoutText(field);
  }

  const input = inputs[field.key];
  input.setAttribute("aria-valuetext", `${getReadoutText(field)} ${field.suffix}`.trim());
  const min = Number(input.min);
  const max = Number(input.max);
  const percent = ((Number(input.value) - min) / (max - min)) * 100;
  input.style.setProperty("--fill", `${clamp(percent, 0, 100)}%`);
}

function updateAllControls() {
  FIELDS.forEach(updateReadout);
}

function getPayload() {
  return Object.fromEntries(
    FIELDS.map((field) => [field.key, Number(inputs[field.key].value)]),
  );
}

function applyValues(values) {
  FIELDS.forEach((field) => {
    if (Object.prototype.hasOwnProperty.call(values, field.key)) {
      inputs[field.key].value = String(values[field.key]);
    }
  });
  updateAllControls();
}

function clearPresetSelection() {
  elements.presetButtons.forEach((button) => {
    button.classList.remove("is-active");
  });
}

function selectPreset(presetName) {
  elements.presetButtons.forEach((button) => {
    button.classList.toggle(
      "is-active",
      button.dataset.preset === presetName,
    );
  });
}

function setApiStatus(state, text) {
  elements.apiStatus.className = `api-status is-${state}`;
  elements.apiStatusText.textContent = text;
  if (state === "offline") {
    elements.modelChip.textContent = "AI model offline";
    elements.footerModel.textContent = "offline";
  } else if (state === "degraded") {
    elements.modelChip.textContent = "AI model unavailable";
    elements.footerModel.textContent = "not loaded";
  }
}

function setLoading(isLoading) {
  elements.resultContent.setAttribute("aria-busy", String(isLoading));
  elements.resultContent.classList.toggle("is-loading", isLoading);
  elements.predictButton.disabled = isLoading;
  const label = elements.predictButton.querySelector("span");
  if (label) {
    label.textContent = isLoading ? "Calculating…" : "Predict output";
  }
}

function showError(title, message) {
  elements.errorTitle.textContent = title;
  elements.errorMessage.textContent = message;
  elements.errorBanner.hidden = false;
  elements.resultCard.classList.add("has-error");
}

function hideError() {
  elements.errorBanner.hidden = true;
  elements.resultCard.classList.remove("has-error");
}

function updateGauge(power) {
  const ratio = clamp(power / capacityKw, 0, 1);
  elements.gaugeProgress.style.strokeDasharray = String(GAUGE_CIRCUMFERENCE);
  elements.gaugeProgress.style.strokeDashoffset = String(
    GAUGE_CIRCUMFERENCE * (1 - ratio),
  );
}

function updateEfficiencyBadge(status) {
  const modifier = STATUS_MODIFIERS[String(status).toLowerCase()] || "neutral";
  elements.efficiencyBadge.className = `badge badge--${modifier}`;
  elements.efficiencyBadge.textContent = status || "Unknown";
}

function renderPrediction(data) {
  const power = Number(data.predicted_power_kw);
  const safePower = Number.isFinite(power) ? Math.max(power, 0) : 0;
  const homes = Number(data.estimated_homes_powered);
  const performanceRatio = Number(data.performance_ratio);
  const status = data.efficiency_status || "Unknown";
  const payload = getPayload();

  if (data.model) {
    elements.footerModel.textContent = data.model;
    elements.modelChip.textContent = "AI model ready";
  }
  if (Number.isFinite(Number(data.rated_capacity_kw))) {
    capacityKw = Number(data.rated_capacity_kw);
  }
  elements.capacityValue.textContent = formatNumber(capacityKw, 1);
  elements.powerValue.textContent = formatNumber(safePower, 2);
  elements.homesValue.textContent = Number.isFinite(homes)
    ? formatNumber(homes, 1)
    : formatNumber(safePower / 1.2, 1);
  elements.ratioValue.textContent = Number.isFinite(performanceRatio)
    ? `${formatNumber(performanceRatio * 100, 1)}%`
    : "—";

  updateGauge(safePower);
  updateEfficiencyBadge(status);

  if (status === "No Generation" || safePower <= 0) {
    elements.resultContext.textContent =
      "No usable sunlight is reaching the array. Output is currently zero.";
  } else {
    elements.resultContext.textContent =
      `At ${formatHour(payload.hour_of_day)}, ` +
      `${formatNumber(payload.solar_irradiation, 0)} W/m² and ` +
      `${formatNumber(payload.module_temperature, 0)} °C module temperature ` +
      `produce ${formatNumber(safePower, 2)} kW.`;
  }

  const timestamp = new Date(data.timestamp);
  const formattedTime = Number.isNaN(timestamp.getTime())
    ? new Date().toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      })
    : timestamp.toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      });
  elements.lastUpdated.textContent = `Updated ${formattedTime}`;
  elements.liveAnnouncement.textContent =
    `${formatNumber(safePower, 2)} kilowatts predicted. ` +
    `${status} efficiency. ` +
    `${formatNumber(Number.isFinite(homes) ? homes : 0, 1)} equivalent homes powered.`;
}

function apiErrorMessage(payload, fallback) {
  const message = payload?.error?.message || fallback;
  const fields = Array.isArray(payload?.error?.details)
    ? payload.error.details
        .map((detail) => detail.field)
        .filter(Boolean)
    : [];
  return fields.length > 0
    ? `${message} Fields: ${Array.from(new Set(fields)).join(", ")}.`
    : message;
}

function handleRequestError(error, timedOut) {
  if (error instanceof ApiError) {
    if (error.status === 503) {
      setApiStatus("degraded", "Model unavailable");
      showError(
        "Model unavailable",
        "The API is running but the trained model is not loaded. " +
          "Run the training pipeline, then retry.",
      );
      return;
    }
    setApiStatus("online", "API online");
    showError("Prediction rejected", error.message);
    return;
  }

  if (error?.name === "AbortError" && timedOut) {
    setApiStatus("offline", "API timeout");
    showError(
      "Request timed out",
      `The API did not answer within ${REQUEST_TIMEOUT_MS / 1000} seconds. ` +
        "Check that the Flask server is running and responsive.",
    );
    return;
  }

  setApiStatus("offline", "API offline");
  showError(
    "API offline",
    `Could not reach ${API_BASE_URL}. Start the server by double-clicking ` +
      "run.bat (Windows) or running python api/app.py, then click Retry.",
  );
}

async function requestPrediction() {
  clearTimeout(debounceTimer);
  if (activeController) {
    activeController.abort();
  }

  const sequence = ++requestSequence;
  const controller = new AbortController();
  activeController = controller;
  let timedOut = false;
  const timeoutId = window.setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, REQUEST_TIMEOUT_MS);

  setLoading(true);
  hideError();

  try {
    const response = await fetch(`${API_BASE_URL}/predict`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
      },
      body: JSON.stringify(getPayload()),
      signal: controller.signal,
    });
    const payload = await response.json().catch(() => null);

    if (sequence !== requestSequence) {
      return;
    }

    if (!response.ok) {
      throw new ApiError(
        apiErrorMessage(payload, `Request failed with status ${response.status}.`),
        response.status,
        payload,
      );
    }

    if (!payload || typeof payload !== "object") {
      throw new ApiError("The API returned an invalid response.", response.status, null);
    }

    renderPrediction(payload);
    setApiStatus("online", "API online");
    hideError();
  } catch (error) {
    if (sequence !== requestSequence) {
      return;
    }
    handleRequestError(error, timedOut);
  } finally {
    clearTimeout(timeoutId);
    if (sequence === requestSequence) {
      activeController = null;
      setLoading(false);
    }
  }
}

async function checkHealth() {
  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), 5000);
  setApiStatus("loading", "Connecting to model…");

  try {
    const response = await fetch(`${API_BASE_URL}/health`, {
      headers: { Accept: "application/json" },
      signal: controller.signal,
    });
    const payload = await response.json().catch(() => null);

    if (response.ok && payload?.model_loaded) {
      setApiStatus("online", "API online");
      elements.footerModel.textContent = payload.model_name || "ready";
      elements.modelChip.textContent = "AI model ready";
      if (Number.isFinite(Number(payload.rated_capacity_kw))) {
        capacityKw = Number(payload.rated_capacity_kw);
        elements.capacityValue.textContent = formatNumber(capacityKw, 1);
      }
      hideError();
      return true;
    }

    if (response.status === 503) {
      setApiStatus("degraded", "Model unavailable");
      elements.footerModel.textContent = "not loaded";
      showError(
        "Model unavailable",
        "The API is online but the model could not be loaded. " +
          "Run `python src/train_and_evaluate.py`, then retry.",
      );
      return false;
    }

    throw new Error(`Health check failed with status ${response.status}.`);
  } catch (error) {
    setApiStatus("offline", "API offline");
    elements.footerModel.textContent = "offline";
    showError(
      "API offline",
      `Could not reach ${API_BASE_URL}. Start the server by double-clicking ` +
        "run.bat (Windows) or running python api/app.py, then click Retry.",
    );
    return false;
  } finally {
    clearTimeout(timeoutId);
  }
}

function schedulePrediction() {
  window.clearTimeout(debounceTimer);
  debounceTimer = window.setTimeout(requestPrediction, DEBOUNCE_MS);
}

FIELDS.forEach((field) => {
  const input = inputs[field.key];
  input.addEventListener("input", () => {
    updateReadout(field);
    clearPresetSelection();
    schedulePrediction();
  });
  input.addEventListener("change", () => {
    updateReadout(field);
  });
});

elements.presetButtons.forEach((button) => {
  button.addEventListener("click", () => {
    const presetName = button.dataset.preset;
    const preset = PRESETS[presetName];
    if (!preset) {
      return;
    }
    window.clearTimeout(debounceTimer);
    applyValues(preset);
    selectPreset(presetName);
    requestPrediction();
  });
});

elements.form.addEventListener("submit", (event) => {
  event.preventDefault();
  window.clearTimeout(debounceTimer);
  clearPresetSelection();
  requestPrediction();
});

elements.defaultButton.addEventListener("click", () => {
  applyValues(DEFAULTS);
  clearPresetSelection();
  requestPrediction();
});

elements.resetButton.addEventListener("click", () => {
  applyValues(DEFAULTS);
  clearPresetSelection();
  requestPrediction();
});

elements.retryButton.addEventListener("click", async () => {
  window.clearTimeout(debounceTimer);
  elements.retryButton.disabled = true;
  const healthy = await checkHealth();
  elements.retryButton.disabled = false;
  if (healthy) {
    await requestPrediction();
  }
});

function initialize() {
  elements.footerApi.textContent = API_BASE_URL;
  elements.gaugeProgress.style.strokeDasharray = String(GAUGE_CIRCUMFERENCE);
  elements.gaugeProgress.style.strokeDashoffset = String(GAUGE_CIRCUMFERENCE);
  elements.capacityValue.textContent = formatNumber(RATED_CAPACITY_KW, 1);
  updateAllControls();

  checkHealth().then((healthy) => {
    if (healthy) {
      requestPrediction();
    }
  });
}

initialize();
