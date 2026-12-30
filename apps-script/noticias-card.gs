/**
 * Notícias no layout de cards (cabeçalho azul, seções numeradas, rodapé laranja).
 * Colar como arquivo novo "NoticiasCard.gs" no projeto "Plantão – Automações" e rodar criarGatilhosNoticiaCard() uma vez.
 * 11h30: lê a notícia do dia (aba Notícias), monta as seções só com fatos da matéria e grava no Drive.
 * 12h00: o GitHub desenha a arte.  13h30: a arte vai para o Drive e entra no post das 17h no lugar da arte antiga.
 */
const NC_JSON_ID = '1aOBIey_Lt0jIZyNXYNwMGRSNR1EAbtS8';
const NC_REPO = 'interesseirosdeplantao-source/interesseiros-reels';
const NC_PLANILHA = '1JEWE89RWq_xl0-8z8T4sksQhU451eGzOYmCFEC9MLtk';
const NC_PASTA = 'Artes de notícias (cards)';
const NC_TZ = 'America/Sao_Paulo';

function prepararNoticiaCard() {
  const hoje = Utilities.formatDate(new Date(), NC_TZ, 'dd/MM/yyyy');
  const sh = SpreadsheetApp.openById(NC_PLANILHA).getSheetByName('Notícias');
  if (!sh || sh.getLastRow() < 2) return;
  const linhas = sh.getRange(2, 1, sh.getLastRow() - 1, 12).getDisplayValues();
  const r = linhas.reverse().find(l => l[0] === hoje && l[6]);
  if (!r) { ncLog_('nenhuma notícia hoje'); return; }
  const [, titulo, cidade, resumo, , fonte, url] = r;
  const texto = ncTexto_(url);
  if (texto.length < 300) { ncLog_('não consegui ler a matéria: ' + url); return; }
  const prompt = 'Organize esta notícia para um post informativo de Instagram sobre pets. Hoje é ' + hoje + '.\n' +
    'REGRAS: use SOMENTE fatos escritos no texto abaixo; não invente nem complete nada; não mude números, datas, horários, endereços, telefones ou nomes. ' +
    'Se o texto não traz uma informação, não crie a seção dela.\n' +
    'Responda SÓ um JSON: {"local":"CIDADE · UF","titulo":"até 42 caracteres, frase direta","destaque":"1 ou 2 palavras do título para destacar (ex.: grátis)",' +
    '"subtitulo":"até 110 caracteres","secoes":[{"rotulo":"Quando | Onde | Como participar | Quem pode | Tenha em mãos | O que é | Atenção | Vacina | Adoção","texto":"até 150 caracteres"}],"fonte":"veículo"}\n' +
    'Cada rótulo é UM só da lista (nunca junte dois). Use de 2 a 4 seções, na ordem mais útil para o tutor.\n\nTÍTULO ORIGINAL: ' + titulo + '\nCIDADE: ' + cidade + '\nRESUMO: ' + resumo + '\n\nTEXTO DA MATÉRIA:\n' + texto.slice(0, 6000);
  let n = null;
  for (let t = 0; t < 3 && !(n && n.titulo && n.secoes && n.secoes.length >= 2); t++) {
    if (t) Utilities.sleep(20000);
    try { n = ncJson_(ncGemini_(prompt)); } catch (e) { n = null; }
  }
  if (!n || !n.titulo || !n.secoes || n.secoes.length < 2) { ncLog_('Gemini não montou as seções'); return; }
  // conferência: todo número do card precisa existir na matéria
  const norm = s => String(s).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  const txt = norm(texto + ' ' + titulo);
  const tudo = [n.titulo, n.subtitulo].concat(n.secoes.map(s => s.texto)).join(' ');
  const falso = (tudo.match(/\d+(?:[.,:h]\d+)*/g) || []).find(x => txt.indexOf(norm(x)) < 0 && txt.indexOf(norm(x.replace('h', ':'))) < 0);
  if (falso) { ncLog_('DESCARTADO: o número "' + falso + '" não está na matéria'); return; }
  n.data = hoje;
  n.fonte = (n.fonte || fonte) + ' (' + hoje + ')';
  DriveApp.getFileById(NC_JSON_ID).setContent(JSON.stringify(n));
  ncLog_('seções prontas: ' + n.titulo);
}

function publicarNoticiaCard() {
  const hoje = new Date();
  const dia = Utilities.formatDate(hoje, NC_TZ, 'dd/MM/yyyy');
  const fila = SpreadsheetApp.openById(NC_PLANILHA).getSheetByName('Fila de publicação');
  // posts de notícia de hoje ainda não publicados (A Data, D Tipo, E Mídias, G Status, H Resultado, I Origem)
  const posts = fila.getDataRange().getDisplayValues().map((l, i) => ({ n: i + 1, l: l }))
    .filter(x => x.l[0] === dia && /not[ií]cia|utilidade/i.test(x.l[8]) && /agendado/i.test(x.l[6]));
  if (!posts.length) { ncLog_('nenhum post de notícia na fila hoje'); return; }
  const base = Utilities.formatDate(hoje, NC_TZ, 'yyyy-MM-dd');
  const baixar = nome => {
    const r = UrlFetchApp.fetch('https://raw.githubusercontent.com/' + NC_REPO + '/main/noticias/' + nome + '?t=' + Date.now(), { muteHttpExceptions: true });
    return r.getResponseCode() === 200 ? r.getBlob().setName('noticia-' + nome) : null;
  };
  const it = DriveApp.getFoldersByName(NC_PASTA);
  const pasta = it.hasNext() ? it.next() : DriveApp.createFolder(NC_PASTA);
  posts.forEach(x => {
    const b = baixar(base + (/story/i.test(x.l[3]) ? '-story' : '') + '.png');
    if (!b) {  // sem a arte de cards, não sai com a arte antiga (pedido da Mariana, 30/12)
      fila.getRange(x.n, 7, 1, 2).setValues([['cancelado', 'sem a arte de cards hoje']]);
      ncLog_('linha ' + x.n + ': arte de cards não ficou pronta, post cancelado');
      return;
    }
    const arq = pasta.createFile(b);
    arq.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
    fila.getRange(x.n, 5).setValue(arq.getId());
    ncLog_('linha ' + x.n + ': arte de cards no post das ' + x.l[1] + ': ' + arq.getUrl());
  });
}

function criarGatilhosNoticiaCard() {
  ScriptApp.getProjectTriggers().filter(t => ['prepararNoticiaCard', 'publicarNoticiaCard'].indexOf(t.getHandlerFunction()) >= 0).forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('prepararNoticiaCard').timeBased().everyDays(1).atHour(11).nearMinute(30).inTimezone(NC_TZ).create();
  ScriptApp.newTrigger('publicarNoticiaCard').timeBased().everyDays(1).atHour(13).nearMinute(30).inTimezone(NC_TZ).create();
}

function ncTexto_(url) {
  try {
    const h = UrlFetchApp.fetch(url, { muteHttpExceptions: true, followRedirects: true }).getContentText();
    return (h.match(/<p[\s>][\s\S]*?<\/p>/gi) || []).map(p => p.replace(/<[^>]+>/g, '')).join('\n')
      .replace(/&nbsp;/g, ' ').replace(/&quot;/g, '"').replace(/&#39;|&#039;/g, "'").replace(/&amp;/g, '&').replace(/[ \t]+/g, ' ').trim();
  } catch (e) { return ''; }
}

function ncGemini_(prompt) {
  const chave = PropertiesService.getScriptProperties().getProperty('GEMINI_KEY');
  const body = { contents: [{ role: 'user', parts: [{ text: prompt }] }], generationConfig: { temperature: 0.2 } };
  for (const m of ['gemini-flash-latest', 'gemini-flash-lite-latest', 'gemini-2.5-flash']) {
    const r = UrlFetchApp.fetch('https://generativelanguage.googleapis.com/v1beta/models/' + m + ':generateContent',
      { method: 'post', contentType: 'application/json', muteHttpExceptions: true, headers: { 'x-goog-api-key': chave }, payload: JSON.stringify(body) });
    if (r.getResponseCode() === 200) {
      const c = (JSON.parse(r.getContentText()).candidates || [])[0];
      return c && c.content ? c.content.parts.map(p => p.text || '').join('') : '';
    }
    if (r.getResponseCode() === 429) Utilities.sleep(15000);
  }
  return '';
}

function ncJson_(t) {
  const s = String(t || ''); const i = s.indexOf('{'), j = s.lastIndexOf('}');
  if (i < 0 || j < 0) return null;
  try { return JSON.parse(s.slice(i, j + 1)); } catch (e) { return null; }
}

function ncLog_(msg) {
  try { SpreadsheetApp.openById(NC_PLANILHA).getSheetByName('Log').appendRow([Utilities.formatDate(new Date(), NC_TZ, 'dd/MM/yyyy HH:mm'), 'noticiaCard', String(msg).slice(0, 500)]); } catch (e) { }
}
