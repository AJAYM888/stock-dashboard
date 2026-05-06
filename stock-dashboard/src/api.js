const BASE = import.meta.env.VITE_API_URL || "https://stockbackend-h8tk.onrender.com/";

const get  = (url) => fetch(`${BASE}${url}`).then(r => r.json());
const post = (url) => fetch(`${BASE}${url}`, { method: "POST" }).then(r => r.json());

export const api = {
  health:     ()             => get("/api/health"),
  watchlist:  ()             => get("/api/watchlist"),
  price:      (sym, days=365)=> get(`/api/price/${sym}?days=${days}`),
  macro:      (metric, days) => get(`/api/macro/${metric}?days=${days||90}`),
  news:       (sym)          => get(`/api/news/${sym}`),
  quarterly:  (sym)          => get(`/api/quarterly/${sym}`),
  bundle:     (sym, horizon) => get(`/api/bundle/${sym}?horizon=${horizon||"medium"}`),
  analyze:    (sym, horizon) => post(`/api/analyze/${sym}?horizon=${horizon||"medium"}`),
};