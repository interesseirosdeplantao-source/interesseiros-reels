/**
 * Métricas por post + "portão" para começar a pagar anúncio (plano de 16/12/2026).
 * Usa o mesmo token da Meta do Publicador (META_PAGE_TOKEN e META_IG_ID nas Propriedades do script). Grátis.
 * Colar como arquivo novo "Metricas.gs" no "Plantão – Automações" e rodar criarGatilhoMetricas() uma vez
 * (não cria acionador novo: troca o de hora em hora do SemFotoDeLoja por rotinaDeHora, que faz as duas coisas).
 *
 * Toda segunda a partir das 9h (e quando rodar à mão):
 *  - aba "Métricas": uma linha por post do Instagram dos últimos 45 dias (atualiza as que já existem):
 *    alcance, visualizações, envios, salvamentos, curtidas, comentários, "QUERO", visitas ao perfil, seguidores.
 *  - aba "Portão do anúncio": uma linha por semana com a mediana de alcance, quais Reels passaram de 2x a mediana,
 *    % de alcance em quem não segue e o sinal "PODE TESTAR R$ 6/dia" ou "AINDA NÃO".
 */
const MT_GRAPH = 'https://graph.facebook.com/v23.0';
const MT_PLANILHA = '1JEWE89RWq_xl0-8z8T4sksQhU451eGzOYmCFEC9MLtk';
const MT_TZ = 'America/Sao_Paulo';
const MT_CAB = ['Data', 'Tipo', 'Legenda (início)', 'Alcance', 'Visualizações', 'Envios', 'Salvamentos', 'Curtidas', 'Comentários',
  'Comentários QUERO', 'Visitas ao perfil', 'Seguidores ganhos', '(Envios+Salvos)/Alcance', 'Link', 'ID', 'Atualizado em'];

function metricasSemana() {
  const p = PropertiesService.getScriptProperties();
  const tk = p.getProperty('META_PAGE_TOKEN'), ig = p.getProperty('META_IG_ID');
  if (!tk || !ig) { mtLog_('sem META_PAGE_TOKEN / META_IG_ID'); return; }
  const ss = SpreadsheetApp.openById(MT_PLANILHA);
  const sh = mtAba_(ss, 'Métricas', MT_CAB);
  const lim = Date.now() - 45 * 864e5;

  // posts recentes
  let url = MT_GRAPH + '/' + ig + '/media?fields=id,timestamp,media_type,media_product_type,caption,permalink,like_count,comments_count&limit=50&access_token=' + encodeURIComponent(tk);
  const posts = [];
  for (let pag = 0; pag < 4 && url; pag++) {
    const j = mtGet_(url); if (!j) break;
    (j.data || []).forEach(m => { if (new Date(m.timestamp).getTime() >= lim) posts.push(m); });
    const ultimo = (j.data || []).slice(-1)[0];
    url = (j.paging && j.paging.next && ultimo && new Date(ultimo.timestamp).getTime() >= lim) ? j.paging.next : null;
  }

  // confere uma vez se o token pode ler as métricas (precisa da permissão instagram_manage_insights)
  if (posts.length) {
    const r = UrlFetchApp.fetch(MT_GRAPH + '/' + posts[0].id + '/insights?metric=reach&access_token=' + encodeURIComponent(tk), { muteHttpExceptions: true });
    if (r.getResponseCode() !== 200) mtLog_('SEM ACESSO ÀS MÉTRICAS (token sem instagram_manage_insights?): ' + r.getContentText().slice(0, 300));
  }

  const atuais = sh.getLastRow() > 1 ? sh.getRange(2, 15, sh.getLastRow() - 1, 1).getDisplayValues().flat() : [];
  const agora = Utilities.formatDate(new Date(), MT_TZ, 'dd/MM/yyyy HH:mm');
  const inicio = Date.now();
  const tq = '&access_token=' + encodeURIComponent(tk);
  // de 5 em 5 posts, chamadas em paralelo (fetchAll) com pausa entre os lotes: cabe nos 6 min e respeita o limite da Meta
  for (let b = 0; b < posts.length && Date.now() - inicio < 270000; b += 5) {
    if (b) Utilities.sleep(1200);
    const lote = posts.slice(b, b + 5);
    const tipos = lote.map(m => m.media_product_type === 'REELS' ? 'reels' : (m.media_type === 'CAROUSEL_ALBUM' ? 'carrossel' : (m.media_product_type === 'STORY' ? 'story' : 'feed')));
    const pedidos = [];
    lote.forEach((m, i) => {
      const met = tipos[i] === 'reels' ? 'reach,views,shares,saved' : 'reach,views,shares,saved,profile_visits,follows';
      pedidos.push({ url: MT_GRAPH + '/' + m.id + '/insights?metric=' + met + tq, muteHttpExceptions: true });
      pedidos.push({ url: m.comments_count ? MT_GRAPH + '/' + m.id + '/comments?fields=text&limit=100' + tq : null, muteHttpExceptions: true });
    });
    const reais = pedidos.filter(x => x.url);
    let r0;
    try { r0 = UrlFetchApp.fetchAll(reais); } catch (e) { Utilities.sleep(8000); r0 = UrlFetchApp.fetchAll(reais); }
    let k = 0;
    const resp = pedidos.map(x => x.url ? r0[k++] : null);
    const linhas = [];
    lote.forEach((m, i) => {
      const ins = {};
      try {
        const r = resp[2 * i];
        if (r.getResponseCode() === 200) JSON.parse(r.getContentText()).data.forEach(d => {
          ins[d.name] = d.values ? d.values[0].value : (d.total_value ? d.total_value.value : '');
        });
        else if (b === 0 && i === 0) mtLog_('insights ' + r.getResponseCode() + ': ' + r.getContentText().slice(0, 200));
      } catch (e) { }
      let quero = 0;
      try { const c = resp[2 * i + 1]; if (c && c.getResponseCode() === 200) quero = (JSON.parse(c.getContentText()).data || []).filter(x => /quero/i.test(x.text || '')).length; } catch (e) { }
      const v = k => (ins[k] === undefined ? '' : ins[k]);
      const taxa = ins.reach ? ((Number(ins.shares || 0) + Number(ins.saved || 0)) / Number(ins.reach)) : '';
      linhas.push([m, [Utilities.formatDate(new Date(m.timestamp), MT_TZ, 'dd/MM/yyyy HH:mm'), tipos[i], String(m.caption || '').slice(0, 60),
        v('reach'), v('views'), v('shares'), v('saved'), m.like_count || 0, m.comments_count || 0, quero, v('profile_visits'), v('follows'),
        taxa === '' ? '' : Math.round(taxa * 1000) / 10 + '%', m.permalink, "'" + m.id, agora]]);
    });
    linhas.forEach(([m, linha]) => {
      const i = atuais.indexOf(String(m.id));
      if (i >= 0) sh.getRange(i + 2, 1, 1, linha.length).setValues([linha]);
      else { sh.appendRow(linha); atuais.push(String(m.id)); }
    });
    SpreadsheetApp.flush();
  }
  if (sh.getLastRow() > 2) sh.getRange(2, 1, sh.getLastRow() - 1, MT_CAB.length).sort({ column: 1, ascending: false });

  portao_(ss, sh, tk, ig);
  mtLog_(posts.length + ' posts atualizados');
}

/** Regra do plano: começar a pagar só quando 2 a 3 Reels (últimas 4 semanas) passarem de 2x a mediana de alcance,
 *  com (envios + salvos) ≥ 1% do alcance. Meta prática: 200+ visualizações. */
function portao_(ss, sh, tk, ig) {
  const v = sh.getRange(2, 1, sh.getLastRow() - 1, MT_CAB.length).getValues();
  const lim = Date.now() - 28 * 864e5;
  const dt = s => { const m = String(s).match(/(\d{2})\/(\d{2})\/(\d{4})/); return m ? new Date(+m[3], +m[2] - 1, +m[1]) : null; };
  const recentes = v.filter(r => { const d = r[0] instanceof Date ? r[0] : dt(r[0]); return d && d.getTime() >= lim && r[1] !== 'story'; });
  const alc = recentes.map(r => Number(r[3]) || 0).sort((a, b) => a - b);
  const med = alc.length ? (alc.length % 2 ? alc[(alc.length - 1) / 2] : (alc[alc.length / 2 - 1] + alc[alc.length / 2]) / 2) : 0;
  const venc = recentes.filter(r => r[1] === 'reels' && Number(r[3]) > 2 * med && Number(r[3]) > 0 &&
    (Number(r[5] || 0) + Number(r[6] || 0)) / Number(r[3]) >= 0.01);
  const com200 = venc.filter(r => Number(r[4]) >= 200).length;

  // % do alcance da conta (7 dias) em quem não segue
  let naoSeg = '';
  try {
    const ate = Math.floor(Date.now() / 1000), de = ate - 7 * 86400;
    const j = mtGet_(MT_GRAPH + '/' + ig + '/insights?metric=reach&period=day&metric_type=total_value&breakdown=follow_type&since=' + de + '&until=' + ate + '&access_token=' + encodeURIComponent(tk), true);
    const res = j && j.data && j.data[0] && j.data[0].total_value && j.data[0].total_value.breakdowns && j.data[0].total_value.breakdowns[0].results;
    if (res) {
      let tot = 0, ns = 0;
      res.forEach(x => { tot += x.value; if (/NON_FOLLOWER/i.test(x.dimension_values.join(','))) ns += x.value; });
      naoSeg = tot ? Math.round(ns / tot * 100) + '%' : '';
    }
  } catch (e) { }

  const sinal = venc.length >= 2 ? (com200 >= 1 ? 'PODE TESTAR R$ 6/dia por 7 dias no melhor Reel' : 'QUASE: 2+ Reels acima de 2x, falta um com 200+ visualizações') : 'AINDA NÃO (R$ 0, seguir melhorando o conteúdo)';
  const pt = mtAba_(ss, 'Portão do anúncio', ['Semana de', 'Posts (28 dias)', 'Mediana de alcance', 'Reels acima de 2x (com envios+salvos ≥1%)', 'Desses, com 200+ views', '% alcance em quem não segue (7 dias)', 'Sinal', 'Reels vencedores']);
  pt.appendRow([Utilities.formatDate(new Date(), MT_TZ, 'dd/MM/yyyy'), recentes.length, med, venc.length, com200, naoSeg, sinal, venc.map(r => r[13]).join('\n')]);
}

/** O Apps Script aceita no máximo 20 acionadores por projeto. Para não criar mais um, as métricas pegam carona
 *  no acionador de hora em hora do SemFotoDeLoja: ele vira "rotinaDeHora", que roda o semFotoDeLoja toda hora
 *  e as métricas uma vez por semana (segunda, a partir das 9h). */
function rotinaDeHora() {
  if (typeof semFotoDeLoja === 'function') { try { semFotoDeLoja(); } catch (e) { mtLog_('semFotoDeLoja: ' + e.message); } }
  const agora = new Date();
  const dia = Utilities.formatDate(agora, MT_TZ, 'u'), hora = Number(Utilities.formatDate(agora, MT_TZ, 'H'));
  const semana = Utilities.formatDate(agora, MT_TZ, 'YYYY-ww');
  const p = PropertiesService.getScriptProperties();
  if (dia === '1' && hora >= 9 && p.getProperty('METRICAS_SEMANA') !== semana) {
    p.setProperty('METRICAS_SEMANA', semana);
    metricasSemana();
  }
}

function criarGatilhoMetricas() {
  ScriptApp.getProjectTriggers()
    .filter(t => ['metricasSemana', 'semFotoDeLoja', 'rotinaDeHora'].indexOf(t.getHandlerFunction()) >= 0)
    .forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('rotinaDeHora').timeBased().everyHours(1).create();
  metricasSemana();
}

function mtGet_(url, silencioso) {
  const r = UrlFetchApp.fetch(url, { muteHttpExceptions: true });
  if (r.getResponseCode() !== 200) { if (!silencioso) mtLog_('Meta ' + r.getResponseCode() + ': ' + r.getContentText().slice(0, 200)); return null; }
  return JSON.parse(r.getContentText());
}

function mtAba_(ss, nome, cab) {
  let sh = ss.getSheetByName(nome);
  if (!sh) { sh = ss.insertSheet(nome); sh.appendRow(cab); sh.setFrozenRows(1); sh.getRange(1, 1, 1, cab.length).setFontWeight('bold'); }
  return sh;
}

function mtLog_(msg) {
  try { SpreadsheetApp.openById(MT_PLANILHA).getSheetByName('Log').appendRow([Utilities.formatDate(new Date(), MT_TZ, 'dd/MM/yyyy HH:mm'), 'metricas', String(msg).slice(0, 500)]); } catch (e) { }
}
