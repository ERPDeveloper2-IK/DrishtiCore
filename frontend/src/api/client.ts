import axios from "axios";

const baseURL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export const apiClient = axios.create({
  baseURL,
  timeout: 30_000,
  headers: {
    "Content-Type": "application/json",
    "X-Client-Name": "drishticore-web",
  },
});

if (import.meta.env.DEV) {
  apiClient.interceptors.request.use((config) => {
    // eslint-disable-next-line no-console
    console.debug("[DrishtiCore]", config.method?.toUpperCase(), config.url);
    return config;
  });
  apiClient.interceptors.response.use(
    (res) => {
      // eslint-disable-next-line no-console
      console.debug("[DrishtiCore]", res.status, res.config.url);
      return res;
    },
    (err) => {
      // eslint-disable-next-line no-console
      console.warn("[DrishtiCore]", err?.message);
      return Promise.reject(err);
    },
  );
}
