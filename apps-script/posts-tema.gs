/**
 * Posts da semana no MODELO NOVO (feitos pelo GitHub no domingo, semana.py).
 * Segunda 10h (importarPostTema): confere cada capa com o Gemini (bicho deformado = fora), leva para o Drive
 * e preenche a "Fila de publicação" de hoje até daqui a 6 dias:
 *   - carrosséis: terça, quarta e domingo, 20h;
 *   - posts de uma imagem: vagas que sobrarem às 12:30 e 20:00 (no máximo 2 posts por dia, contando Reels e Canva);
 *   - stories: 12:00, um por dia.
 * ativarModeloNovo(): rodar UMA vez. Desliga os robôs antigos (postsDaSemanaV2 e carrosselTemas).
 */
const PT_RAW = 'https://raw.githubusercontent.com/interesseirosdeplantao-source/interesseiros-reels/main/posts/';
const PT_PLANILHA = '1JEWE89RWq_xl0-8z8T4sksQhU451eGzOYmCFEC9MLtk';
const PT_PASTA = 'Posts de tema (automáticos)';
const PT_TZ = 'America/Sao_Paulo';
let PT_MOTIVO = '';

function importarPostTema() {
  const props = PropertiesService.getScriptProperties();
  const r = UrlFetchApp.fetch(PT_RAW + 'semanas.json?t=' + Date.now(), { muteHttpExceptions: true });
  if (r.getResponseCode() !== 200) { ptLog_('ainda não há pacote da semana no GitHub'); return; }
  const pac = JSON.parse(r.getContentText()).pop();
  if (props.getProperty('SEMANA_PRONTA') === pac) { ptLog_('nada novo (último: ' + pac + ')'); return; }
  const inicio = Date.now(), chavePos = 'SEMANA_POS_' + pac;
  let pos = Number(props.getProperty(chavePos) || 0);
  const itens = JSON.parse(UrlFetchApp.fetch(PT_RAW + pac + '/semana.json?t=' + Date.now()).getContentText()).itens;

  const it = DriveApp.getFoldersByName(PT_PASTA);
  const pasta = it.hasNext() ? it.next() : DriveApp.createFolder(PT_PASTA);
  const fila = SpreadsheetApp.openById(PT_PLANILHA).getSheetByName('Fila de publicação');
  const dias = ptDias_(fila);
  const agora = Utilities.formatDate(new Date(), PT_TZ, 'HH:mm');
  const vagasC = [], vagasF = [], vagasS = [];
  dias.forEach((d, i) => {
    const futuro = h => i > 0 || h > agora;
    if (!d.story && futuro('12:00')) vagasS.push([d, '12:00']);
    if ([2, 3, 0].indexOf(d.semana) >= 0 && d.horas.length < 2 && ptLivre_(d, '20:00') && futuro('20:00')) { vagasC.push([d, '20:00']); d.horas.push('20:00'); }
  });
  dias.forEach((d, i) => ['12:30', '20:00'].forEach(h => {
    if (d.horas.length < 2 && ptLivre_(d, h) && (i > 0 || h > agora)) { vagasF.push([d, h]); d.horas.push(h); }
  }));

  const fora = [], feito = { carrossel: 0, feed: 0, story: 0 };
  const parou = !itens.slice(pos).every(p => {
    if (Date.now() - inicio > 200000) return false;   // limite do Google: 6 min; continua sozinho em 1 min
    props.setProperty(chavePos, String(++pos));        // marca antes, para nunca duplicar posts
    ptItem_(p);
    SpreadsheetApp.flush();
    return true;
  });
  function ptItem_(p) {
    const vagas = p.tipo === 'carrossel' ? vagasC : vagasF;
    const querStory = p.story && vagasS.length;
    if (!vagas.length && !querStory) return;
    const capa = ptBlob_(pac, p.slides[0]);
    if (!ptCapaBoa_(capa)) { fora.push(p.tema + ' (' + PT_MOTIVO + ')'); return; }
    if (vagas.length) {
      const v = vagas.shift();
      const ids = p.slides.map((n, k) => ptSalvar_(pasta, k ? ptBlob_(pac, n) : capa, pac + '-' + n));
      ptFila_(fila, [v[0].data, v[1], 'IG+FB', p.tipo, ids.join('\n'), p.legenda, 'agendado', '', p.tipo === 'feed' ? 'posts da semana' : 'post tema (GitHub, feito com IA)']);
      feito[p.tipo]++;
    }
    if (querStory) {
      const s = vagasS.shift();
      ptFila_(fila, [s[0].data, s[1], 'IG+FB', 'story', ptSalvar_(pasta, ptBlob_(pac, p.story), pac + '-' + p.story), '', 'agendado', '', 'posts da semana']);
      feito.story++;
    }
  }
  if (parou) ScriptApp.newTrigger('importarPostTema').timeBased().after(60000).create();
  else { props.setProperty('SEMANA_PRONTA', pac); props.deleteProperty(chavePos); criarGatilhoPostsTema(); }
  ptLog_(pac + (parou ? ' (continua em 1 min)' : '') + ': ' + feito.carrossel + ' carrosséis, ' + feito.feed + ' posts e ' + feito.story + ' stories na fila' + (fora.length ? '; capa reprovada: ' + fora.join(', ') : ''));
}

/** De hoje a +6 dias: horários já ocupados no feed e se já tem story ao meio-dia. */
function ptDias_(fila) {
  const linhas = fila.getRange(2, 1, Math.max(1, fila.getLastRow() - 1), 9).getDisplayValues();
  const chave = s => String(s).split('/').map(Number).join('/');
  const out = [];
  for (let i = 0; i < 7; i++) {
    const dt = new Date(Date.now() + i * 864e5), data = Utilities.formatDate(dt, PT_TZ, 'dd/MM/yyyy');
    const do_dia = linhas.filter(l => chave(l[0]) === chave(data) && /agendado|metricool|publicado/i.test(l[6]) && /IG/.test(l[2]));
    out.push({
      data: data, semana: Number(Utilities.formatDate(dt, PT_TZ, 'u')) % 7,
      horas: do_dia.filter(l => /feed|carrossel|reels/i.test(l[3])).map(l => l[1]),
      story: do_dia.some(l => /story/i.test(l[3]) && /^12:0/.test(l[1])),
    });
  }
  return out;
}

/** true se não há outro post a menos de 2h30 do horário. */
function ptLivre_(d, h) {
  const m = x => { const p = String(x).split(':'); return Number(p[0]) * 60 + Number(p[1]); };
  return d.horas.every(x => Math.abs(m(x) - m(h)) >= 150);
}

function ptBlob_(pac, nome) { return UrlFetchApp.fetch(PT_RAW + (nome.indexOf('/') > 0 ? '' : pac + '/') + nome).getBlob().setName(nome.split('/').pop()); }

function ptSalvar_(pasta, blob, nome) {
  const f = pasta.createFile(blob.copyBlob().setName(nome));
  f.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
  return f.getId();
}

function ptFila_(fila, linha) { fila.appendRow(linha); }

/** Pergunta ao Gemini se o bicho está normal. Se o Gemini não responder, a capa passa e fica anotado no Log. */
function ptCapaBoa_(blob) {
  const chave = PropertiesService.getScriptProperties().getProperty('GEMINI_KEY');
  const corpo = { contents: [{ role: 'user', parts: [
    { text: 'Esta arte de Instagram tem uma cena com animal. Reprove SÓ se houver um defeito grave, que qualquer pessoa notaria na hora: animal sem cabeça ou sem rosto, ' +
      'cabeça ou pata claramente a mais, corpo derretido, cortado ou duplicado, partes íntimas bem visíveis, ou uma pessoa na cena. ' +
      'São normais e NÃO reprovam: cabeça de lado, olhos fechados, pata dobrada ou escondida, parte do corpo atrás de objeto ou do botão amarelo, fundo desfocado. Na dúvida, aprove. ' +
      'Responda em uma linha: APROVADA ou REPROVADA: motivo em até 8 palavras.' },
    { inline_data: { mime_type: blob.getContentType(), data: Utilities.base64Encode(blob.getBytes()) } }] }], generationConfig: { temperature: 0 } };
  for (const m of ['gemini-flash-lite-latest', 'gemini-flash-latest', 'gemini-flash-lite-latest']) {
    try {
      const r = UrlFetchApp.fetch('https://generativelanguage.googleapis.com/v1beta/models/' + m + ':generateContent',
        { method: 'post', contentType: 'application/json', muteHttpExceptions: true, headers: { 'x-goog-api-key': chave }, payload: JSON.stringify(corpo) });
      if (r.getResponseCode() === 200) {
        const t = JSON.parse(r.getContentText()).candidates[0].content.parts.map(x => x.text || '').join(' ');
        PT_MOTIVO = t.slice(0, 90);
        return !/REPROVADA/i.test(t);
      }
    } catch (e) { }
    Utilities.sleep(4000);
  }
  ptLog_('capa sem conferência (Gemini fora do ar): ' + blob.getName());
  return true;
}

/** Teste (não agenda nada): mostra no Log o que a conferência acha das capas do último pacote. */
function testarCapas() {
  const res = ['tapete', 'cama', 'brinquedos', 'comedouro', 'arranhador'].map(t => t + ': ' + (ptCapaBoa_(ptBlob_('semana-2026-12-30', 'feed-' + t + '-1.png')) ? 'ok' : 'fora') + ' [' + PT_MOTIVO + ']');
  ptLog_('teste das capas: ' + res.join(' | '));
}

/** Rodar UMA vez: desliga os robôs do estilo antigo. Para voltar atrás: trocarParaCatalogo e ativarCarrosselTemas (Code.gs). */
function ativarModeloNovo() {
  const velhos = ['postsDaSemanaV2', 'carrosselTemas'];
  const t = ScriptApp.getProjectTriggers();
  const apagar = t.filter(x => velhos.indexOf(x.getHandlerFunction()) >= 0);
  apagar.forEach(x => ScriptApp.deleteTrigger(x));
  if (!t.some(x => x.getHandlerFunction() === 'importarPostTema')) criarGatilhoPostsTema();
  ptLog_('modelo novo ligado; ' + apagar.length + ' horários dos robôs antigos desligados');
}

function criarGatilhoPostsTema() {
  ScriptApp.getProjectTriggers().filter(t => t.getHandlerFunction() === 'importarPostTema').forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('importarPostTema').timeBased().onWeekDay(ScriptApp.WeekDay.MONDAY).atHour(10).inTimezone(PT_TZ).create();
}

function ptLog_(msg) {
  try { SpreadsheetApp.openById(PT_PLANILHA).getSheetByName('Log').appendRow([Utilities.formatDate(new Date(), PT_TZ, 'dd/MM/yyyy HH:mm'), 'postTema', String(msg).slice(0, 500)]); } catch (e) { }
}
