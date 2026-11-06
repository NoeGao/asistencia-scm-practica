export const escape = value => String(value ?? '').replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
export const labels = {PRESENTE:'Presente', TARDANZA:'Tardanza', AUSENTE:'Ausente'};
export const badge = status => `<span class="badge ${escape(status.toLowerCase())}"><span aria-hidden="true">→</span> ${escape(labels[status])}</span>`;
export const dniField = () => '<label for="dni">DNI del alumno</label><input id="dni" name="dni" inputmode="numeric" pattern="[0-9]{7,8}" minlength="7" maxlength="8" placeholder="Ej. 40123456" required autocomplete="off"><small>7 u 8 dígitos, sin puntos ni espacios.</small>';
export const errorBox = () => '<p class="form-error" role="alert" id="form-error"></p>';
export function table(rows, students = false) {
  if (!rows.length) return '<div class="empty"><span aria-hidden="true">→</span><h3>Todavía no hay registros</h3><p>Los datos aparecerán aquí cuando se registren.</p></div>';
  return `<div class="table-scroll"><table><caption class="sr-only">${students ? 'Listado de alumnos' : 'Registros de asistencia'}</caption><thead><tr><th>Alumno</th><th>DNI</th>${students ? '' : '<th>Fecha</th><th>Entrada</th><th>Estado</th>'}</tr></thead><tbody>${rows.map(r => `<tr><td><strong>${escape(r.name)}</strong></td><td>${escape(r.dni)}</td>${students ? '' : `<td>${escape(r.date)}</td><td>${r.arrival ? escape(r.arrival.slice(11,19)) : '—'}</td><td>${badge(r.status)}</td>`}</tr>`).join('')}</tbody></table></div>`;
}
export function stats(totals, percentage) {
  return `<div class="stats">${Object.entries(labels).map(([key,label]) => `<article><span>${label === 'Presente' ? 'Presentes' : label === 'Ausente' ? 'Ausencias' : 'Tardanzas'}</span><strong class="${key.toLowerCase()}">${totals[key] || 0}</strong><small>${key === 'PRESENTE' ? 'Llegadas a horario' : key === 'TARDANZA' ? 'Llegadas fuera de horario' : 'Ausencias registradas'}</small></article>`).join('')}${percentage !== undefined ? `<article><span>Asistencia</span><strong>${percentage}%</strong><small>Presentes + tardanzas</small></article>` : ''}</div>`;
}
export const skeleton = () => '<div class="skeleton" role="status" aria-label="Cargando registros"></div>';
