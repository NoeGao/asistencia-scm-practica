import {api} from './api.js';
import {store} from './store.js';
import {escape, table, stats, dniField, errorBox, skeleton, labels} from './components.js';
const app = document.querySelector('#app');
let toastTimer;
function toast(message, error = false) {
  const el = document.querySelector('#toast'); el.textContent = message; el.className = error ? 'show error' : 'show';
  clearTimeout(toastTimer); toastTimer = setTimeout(() => el.className = '', 6500);
}
function render(state) {
  app.setAttribute('aria-busy','false');
  const {view, config, records, students, report} = state;
  document.querySelectorAll('nav button').forEach(b => b.setAttribute('aria-current',b.dataset.view === view ? 'page' : 'false'));
  if (!config) return;
  const titles = {attendance:['Asistencia diaria','Un nuevo día para aprender. Registrá cada llegada.'],students:['Alumnos','La información de cada alumno, en un solo lugar.'],reports:['Informes de asistencia','Una mirada clara sobre cada trayectoria escolar.']};
  app.innerHTML = `<section class="page-heading"><div><p class="eyebrow">AULA / ${view === 'attendance' ? 'REGISTRO' : view === 'students' ? 'COMUNIDAD' : 'SEGUIMIENTO'}</p><h1>${titles[view][0]}</h1><p>${titles[view][1]}</p></div><span class="session">● Jornada escolar</span></section>`;
  if (view === 'attendance') {
    const counts = Object.fromEntries(Object.keys(labels).map(k => [k,records.filter(r => r.status === k).length]));
    app.innerHTML += stats(counts) + `<div class="workspace"><section class="card"><div class="card-heading"><span class="icon">→</span><div><h2>Registrar asistencia</h2><p>Identificá al alumno por su DNI.</p></div></div><form id="register">${dniField()}<label for="kind">Tipo de registro</label><select name="kind" id="kind"><option value="arrival">Registrar entrada</option><option value="absent">Registrar ausencia</option></select><p class="hint">Entrada: <strong>${escape(config.entry_time)} h</strong>. Las llegadas posteriores se registran como tardanza.</p>${errorBox()}<button class="primary" type="submit">Registrar asistencia <span>→</span></button></form><p class="footnote">La fecha y la hora se toman del servidor.</p></section><section class="card ledger"><div class="card-heading"><div><h2>Registros de hoy <span class="count">${records.length}</span></h2><p>Seguimiento de la jornada · ${escape(config.today)}</p></div></div>${table(records)}</section></div>`;
    bindForm('register', async form => { const result = await api.register({dni:form.get('dni'),absent:form.get('kind') === 'absent'}); store.set({records:await api.daily()}); toast(`${labels[result.status]} · DNI ${result.dni}. Registro guardado.`); document.querySelector('#dni').focus(); });
  } else if (view === 'students') {
    app.innerHTML += `<div class="workspace"><section class="card"><h2>Nuevo alumno</h2><p>Creá su ficha antes de registrar asistencia.</p><form id="student">${dniField()}<label for="name">Nombre y apellido</label><input id="name" name="name" required minlength="2" maxlength="100" autocomplete="name" placeholder="Ej. Lucía Fernández">${errorBox()}<button class="primary">Guardar alumno →</button></form></section><section class="card ledger"><h2>Comunidad escolar <span class="count">${students.length}</span></h2>${table(students,true)}</section></div>`;
    bindForm('student', async form => { await api.addStudent(Object.fromEntries(form)); store.set({students:await api.students()}); toast('Alumno registrado correctamente.'); });
  } else {
    app.innerHTML += `<section class="card"><h2>Consultar por alumno</h2><form id="report" class="filters"><div>${dniField()}</div><div><label for="start">Desde</label><input type="date" name="start" id="start" value="${config.today.slice(0,7)}-01" max="${config.today}" required></div><div><label for="end">Hasta</label><input type="date" name="end" id="end" value="${config.today}" max="${config.today}" required></div><button class="primary">Consultar informe →</button>${errorBox()}</form></section><section id="report-result" aria-live="polite">${report ? reportHTML(report) : '<div class="empty"><h2>Cada trayectoria tiene su historia</h2><p>Ingresá un DNI y un período para ver el detalle.</p></div>'}</section>`;
    bindForm('report', async form => {
      const params = new URLSearchParams({start:form.get('start'),end:form.get('end')});
      const target = document.querySelector('#report-result'); target.innerHTML = skeleton();
      try { const result = await api.report(form.get('dni'), params); store.get().report = result; store.get().reportQuery = {dni:form.get('dni'),params}; target.innerHTML = reportHTML(result); bindExport(); }
      catch (error) { target.innerHTML = '<div class="empty">No se pudo cargar el informe.</div>'; throw error; }
    });
    bindExport();
  }
}
function reportHTML(report) {
  return `<div class="report-heading"><div><h2>${escape(report.student.name)}</h2><p>DNI ${escape(report.student.dni)} · ${report.total} días registrados</p></div><button id="export" class="secondary">↓ Exportar CSV</button></div>${stats(report.totals,report.percentage)}<p class="hint">El porcentaje incluye presentes y tardanzas. Los días sin registro no cuentan como ausencias.</p><section class="card">${table(report.records)}</section>`;
}
function bindExport() {
  document.querySelector('#export')?.addEventListener('click', async event => {
    const button=event.currentTarget; button.disabled=true;
    try { const {dni,params}=store.get().reportQuery; const blob=await api.csv(dni,params); const url=URL.createObjectURL(blob); const a=document.createElement('a'); a.href=url; a.download=`asistencia-${dni}.csv`; a.click(); setTimeout(()=>URL.revokeObjectURL(url),1000); }
    catch(error){toast(error.message,true);} finally {button.disabled=false;}
  });
}
function bindForm(id, handler) {
  document.querySelector(`#${id}`).addEventListener('submit', async event => {
    event.preventDefault(); const form=event.currentTarget; const button=form.querySelector('button[type="submit"], button'); const error=form.querySelector('.form-error');
    error.textContent=''; button.disabled=true; const original=button.textContent; button.textContent='Procesando…'; form.setAttribute('aria-busy','true');
    try { await handler(new FormData(form)); } catch(e) { error.textContent=e.message; toast(e.message,true); }
    finally {button.disabled=false; button.textContent=original; form.setAttribute('aria-busy','false');}
  });
}
document.querySelectorAll('nav button').forEach(b=>b.addEventListener('click',()=>store.set({view:b.dataset.view})));
store.subscribe(render);
async function initialize() {
  try {
    const [config,students,records]=await Promise.all([api.config(),api.students(),api.daily()]);
    document.querySelector('#today').textContent=new Intl.DateTimeFormat('es-AR',{dateStyle:'long',timeZone:'UTC'}).format(new Date(config.today+'T12:00:00Z'));
    store.set({config,students,records});
  } catch(error) {app.setAttribute('aria-busy','false'); app.innerHTML='<section class="card"><h1>No pudimos cargar el sistema</h1><p id="startup-error"></p><button class="primary" id="retry">Reintentar</button></section>'; document.querySelector('#startup-error').textContent=error.message; document.querySelector('#retry').onclick=initialize;}
}
initialize();
