/**
 * Feed sem "foto de loja em tela cheia" (pedido da Mariana, 17/12/2026).
 * Os posts de produto do robô (postsDaSemanaV2) às vezes saem nos modelos de foto cheia
 * (v2-clenia, v2-clenia2, v2-tarja, v2-simples) usando a foto do vendedor. Esta rotina troca esses
 * posts de FEED para os modelos de card (produto no fundo creme: "card" e "v2-produto-feed", alternando)
 * e manda gerar a arte de novo. Stories, notícias, carrosséis e posts do Canva não mudam.
 * Colar como arquivo novo "SemFotoDeLoja.gs" no "Plantão – Automações" e rodar criarGatilhoSemFotoDeLoja() uma vez.
 */
function semFotoDeLoja() {
  const sh = SpreadsheetApp.openById('1JEWE89RWq_xl0-8z8T4sksQhU451eGzOYmCFEC9MLtk').getSheetByName('Artes');
  const n = sh.getLastRow(); if (n < 2) return;
  const ini = Math.max(2, n - 300);
  const v = sh.getRange(ini, 1, n - ini + 1, 16).getDisplayValues();
  const hoje = new Date(); hoje.setHours(0, 0, 0, 0);
  let k = 0; const trocadas = [];
  v.forEach((r, i) => {
    const obs = r[14], fmt = r[15], m = String(r[1]).match(/(\d{2})\/(\d{2})\/(\d{4})/);
    if (!/post da semana/i.test(obs) || !/^v2-(clenia2?|tarja|simples)-feed$/.test(fmt) || !m) return;
    if (new Date(+m[3], +m[2] - 1, +m[1]) < hoje) return;  // já publicado
    const novo = (k++ % 2) ? 'v2-produto-feed' : 'card';
    sh.getRange(ini + i, 16).setValue(novo);
    sh.getRange(ini + i, 1).setValue('gerar');
    trocadas.push((ini + i) + ' → ' + novo);
  });
  if (trocadas.length) {
    try { SpreadsheetApp.openById('1JEWE89RWq_xl0-8z8T4sksQhU451eGzOYmCFEC9MLtk').getSheetByName('Log')
      .appendRow([Utilities.formatDate(new Date(), 'America/Sao_Paulo', 'dd/MM/yyyy HH:mm'), 'semFotoDeLoja', 'linhas ' + trocadas.join(', ')]); } catch (e) { }
  }
}

function criarGatilhoSemFotoDeLoja() {
  ScriptApp.getProjectTriggers().filter(t => t.getHandlerFunction() === 'semFotoDeLoja').forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('semFotoDeLoja').timeBased().everyHours(1).create();
  semFotoDeLoja();
}
