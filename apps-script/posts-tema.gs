/**
 * Post semanal de tema (carrossel no modelo novo, feito pelo GitHub no domingo).
 * Colar como arquivo novo "PostsTema.gs" no projeto "Plantão – Automações" e rodar criarGatilhoPostsTema() uma vez.
 * Segunda 10h: baixa o carrossel do domingo para o Drive e põe na "Fila de publicação"
 * no primeiro horário livre de quinta, sexta ou sábado (20h de preferência; usa horaLivre_ se existir).
 */
const PT_REPO = 'interesseirosdeplantao-source/interesseiros-reels';
const PT_PLANILHA = '1JEWE89RWq_xl0-8z8T4sksQhU451eGzOYmCFEC9MLtk';
const PT_PASTA = 'Posts de tema (automáticos)';
const PT_TZ = 'America/Sao_Paulo';

function importarPostTema() {
  const props = PropertiesService.getScriptProperties();
  const feitos = JSON.parse(props.getProperty('POSTS_TEMA_FEITOS') || '[]');
  const raw = 'https://raw.githubusercontent.com/' + PT_REPO + '/main/posts/';
  const r = UrlFetchApp.fetch(raw + 'indice.json?t=' + Date.now(), { muteHttpExceptions: true });
  if (r.getResponseCode() !== 200) { ptLog_('ainda não há posts de tema no GitHub'); return; }
  const novos = JSON.parse(r.getContentText()).filter(d => feitos.indexOf(d) < 0);
  if (!novos.length) { ptLog_('nada novo'); return; }
  const dia = novos[novos.length - 1];  // só o mais recente
  const info = JSON.parse(UrlFetchApp.fetch(raw + dia + '/post.json?t=' + Date.now()).getContentText());

  const it = DriveApp.getFoldersByName(PT_PASTA);
  const pasta = it.hasNext() ? it.next() : DriveApp.createFolder(PT_PASTA);
  const ids = info.slides.map(n => {
    const f = pasta.createFile(UrlFetchApp.fetch(raw + dia + '/' + n).getBlob().setName(dia + '-' + n));
    f.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
    return f.getId();
  });

  // quinta, sexta ou sábado desta semana (terça, quarta e domingo 20h são do carrossel de temas)
  let data = null, hora = null;
  const opcoes = [3, 4, 5].map(k => { const d = new Date(); d.setDate(d.getDate() + k); return [d, (typeof horaLivre_ === 'function') ? horaLivre_(d) : '20:00']; });
  const escolhida = opcoes.find(o => o[1] === '20:00') || opcoes.find(o => o[1]);  // 20h de preferência
  if (escolhida) { data = escolhida[0]; hora = escolhida[1]; }
  if (!hora) { ptLog_('quinta a sábado já têm 2 posts; carrossel salvo no Drive sem agendar: ' + info.titulo); feitos.push(dia); props.setProperty('POSTS_TEMA_FEITOS', JSON.stringify(feitos.slice(-20))); return; }
  const fila = SpreadsheetApp.openById(PT_PLANILHA).getSheetByName('Fila de publicação');
  fila.appendRow([Utilities.formatDate(data, PT_TZ, 'dd/MM/yyyy'), hora, 'IG+FB', 'carrossel', ids.join('\n'), info.legenda, 'agendado', '', 'post tema (GitHub, feito com IA)']);
  feitos.push(dia);
  props.setProperty('POSTS_TEMA_FEITOS', JSON.stringify(feitos.slice(-20)));
  ptLog_('agendado ' + Utilities.formatDate(data, PT_TZ, 'dd/MM') + ' ' + hora + ': ' + info.titulo);
}

function criarGatilhoPostsTema() {
  ScriptApp.getProjectTriggers().filter(t => t.getHandlerFunction() === 'importarPostTema').forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('importarPostTema').timeBased().onWeekDay(ScriptApp.WeekDay.MONDAY).atHour(10).inTimezone(PT_TZ).create();
}

function ptLog_(msg) {
  try { SpreadsheetApp.openById(PT_PLANILHA).getSheetByName('Log').appendRow([Utilities.formatDate(new Date(), PT_TZ, 'dd/MM/yyyy HH:mm'), 'postTema', String(msg).slice(0, 500)]); } catch (e) { }
}
