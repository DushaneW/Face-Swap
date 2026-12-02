export class ApiError extends Error {
  constructor(code, detail) { super(code); this.code = code; this.detail = detail; }
}

async function request(method, url, body) {
  let res;
  try {
    res = await fetch(url, {
      method,
      credentials: "same-origin",
      headers: body && !(body instanceof FormData) ? { "Content-Type": "application/json" } : undefined,
      body: body instanceof FormData ? body : body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError("network");
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(data.error || "internal", data.detail);
  return data;
}

// XHR because fetch can't report upload progress
function upload(url, form, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", url);
    xhr.withCredentials = true;
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress?.(e.loaded / e.total);
    xhr.onload = () => {
      let data = {};
      try { data = JSON.parse(xhr.responseText); } catch { /* empty */ }
      xhr.status < 400 ? resolve(data) : reject(new ApiError(data.error || "internal"));
    };
    xhr.onerror = () => reject(new ApiError("network"));
    xhr.send(form);
  });
}

const form = (field, files) => {
  const f = new FormData();
  for (const file of [].concat(files)) f.append(field, file, file.name);
  return f;
};

export const api = {
  status: () => request("GET", "/api/status"),
  setDevice: (device) => request("POST", "/api/device", { device }),
  consent: (accepted) => request("POST", "/api/consent", { accepted }),

  addSources: (files, onProgress) => upload("/api/sources", form("files", files), onProgress),
  removeSource: (id) => request("DELETE", `/api/sources/${id}`),
  clearSources: () => request("DELETE", "/api/sources"),

  setPhoto: (file, det, onProgress) => upload(`/api/photo?threshold=${det.threshold}&size=${det.size}`, form("file", file), onProgress),
  redetect: (det) => request("POST", "/api/photo/detect", det),
  clearPhoto: () => request("DELETE", "/api/photo"),

  setVideo: (file, onProgress) => upload("/api/video", form("file", file), onProgress),
  clearVideo: () => request("DELETE", "/api/video"),
  videoFrame: (t, det) => request("GET", `/api/video/frame?t=${t}&threshold=${det.threshold}&size=${det.size}`),
  setReference: (t, index, det) => request("POST", "/api/video/reference", { t, index, ...det }),
  clearReference: () => request("DELETE", "/api/video/reference"),

  swapPhoto: (selected, settings) => request("POST", "/api/jobs/photo", { selected, settings }),
  renderVideo: (mode, start, max_seconds, settings) => request("POST", "/api/jobs/video", { mode, start, max_seconds, settings }),
  downloadModels: (scope) => request("POST", "/api/jobs/models", { scope }),
  job: (id) => request("GET", `/api/jobs/${id}`),
  cancel: (id) => request("POST", `/api/jobs/${id}/cancel`),
};

export async function follow(job, onUpdate, interval = 250) {
  let current = job;
  onUpdate(current);
  while (current.state === "running") {
    await new Promise((r) => setTimeout(r, interval));
    try { current = await api.job(current.id); } catch (e) { if (e.code !== "network") throw e; continue; }
    onUpdate(current);
  }
  return current;
}
