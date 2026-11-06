const state = {view:'attendance', students:[], records:[], config:null, report:null, reportQuery:null};
const listeners = new Set();
export const store = {
  get: () => state,
  set: patch => { Object.assign(state, patch); listeners.forEach(fn => fn(state)); },
  subscribe: fn => { listeners.add(fn); return () => listeners.delete(fn); },
};