/** @typedef {{dni:string,name:string}} Student */
/** @typedef {{dni:string,date:string,status:'PRESENTE'|'TARDANZA'|'AUSENTE',arrival:string|null,name?:string}} Attendance */
export async function request(path, options = {}) {
  let response;
  try { response = await fetch(`/api${path}`, { ...options, headers: {'Content-Type':'application/json', ...options.headers} }); }
  catch { throw new Error('No se pudo conectar con el servidor. Intentá nuevamente.'); }
  if (!response.ok) { const error = await response.json().catch(() => ({})); throw new Error(error.message || 'No se pudo completar la operación.'); }
  return response;
}
export const api = {
  config: () => request('/config').then(r => r.json()),
  students: () => request('/students').then(r => r.json()),
  daily: () => request('/attendance').then(r => r.json()),
  addStudent: data => request('/students', {method:'POST',body:JSON.stringify(data)}).then(r => r.json()),
  register: data => request('/attendance', {method:'POST',body:JSON.stringify(data)}).then(r => r.json()),
  report: (dni, params) => request(`/reports/${encodeURIComponent(dni)}?${params}`).then(r => r.json()),
  csv: (dni, params) => request(`/reports/${encodeURIComponent(dni)}/csv?${params}`).then(r => r.blob()),
};