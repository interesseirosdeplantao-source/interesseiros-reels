/**
 * Reels automáticos – importa os vídeos montados pelo GitHub para o Drive e a planilha.
 * Colar como arquivo novo "Reels.gs" no projeto "Plantão – Automações".
 * Rodar uma vez criarGatilhoReels() para agendar (todo dia 20, por volta das 15h).
 */
const REELS_REPO = 'interesseirosdeplantao-source/interesseiros-reels';
const REELS_PLANILHA = '1JEWE89RWq_xl0-8z8T4sksQhU451eGzOYmCFEC9MLtk';
const REELS_ABA = 'Reels prontos';
const REELS_PASTA = 'Reels prontos (automáticos)';
// pacotes de teste de 16/12 (não importar)
const REELS_IGNORAR = ['reels-2026-12-16-1606', 'reels-2026-12-16-1610', 'reels-2026-12-16-1612'];

function importarReels() {
  const props = PropertiesService.getScriptProperties();
  const jaImportados = JSON.parse(props.getProperty('REELS_IMPORTADOS') || '[]').concat(REELS_IGNORAR);
  const resp = UrlFetchApp.fetch('https://api.github.com/repos/' + REELS_REPO + '/releases?per_page=5',
    { muteHttpExceptions: true, headers: { Accept: 'application/vnd.github+json' } });
  if (resp.getResponseCode() !== 200) throw new Error('GitHub respondeu ' + resp.getResponseCode());
  const releases = JSON.parse(resp.getContentText()).filter(r => jaImportados.indexOf(r.tag_name) < 0).reverse();
  if (!releases.length) { Logger.log('Nada novo.'); return; }

  const pasta = pastaReels_();
  const aba = abaReels_();
  releases.forEach(rel => {
    const assets = {};
    rel.assets.forEach(a => assets[a.name] = a.browser_download_url);
    if (!assets['legendas.csv']) return;
    const linhas = Utilities.parseCsv(UrlFetchApp.fetch(assets['legendas.csv']).getContentText('UTF-8'));
    const sub = pasta.createFolder(rel.tag_name);
    linhas.slice(1).forEach(l => {
      const [arquivo, legenda, produto, loja, id, credito] = l;
      if (!assets[arquivo]) return;
      const blob = UrlFetchApp.fetch(assets[arquivo]).getBlob().setName(arquivo);
      const f = sub.createFile(blob);
      f.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
      aba.appendRow([new Date(), rel.tag_name, arquivo, f.getUrl(), legenda, produto, loja, id, credito, 'pronto (falta música)']);
    });
    jaImportados.push(rel.tag_name);
  });
  props.setProperty('REELS_IMPORTADOS', JSON.stringify(jaImportados.slice(-24)));
}

function pastaReels_() {
  const it = DriveApp.getFoldersByName(REELS_PASTA);
  return it.hasNext() ? it.next() : DriveApp.createFolder(REELS_PASTA);
}

function abaReels_() {
  const ss = SpreadsheetApp.openById(REELS_PLANILHA);
  let aba = ss.getSheetByName(REELS_ABA);
  if (!aba) {
    aba = ss.insertSheet(REELS_ABA);
    aba.appendRow(['Importado em', 'Pacote', 'Arquivo', 'Vídeo no Drive', 'Legenda', 'Produto', 'Loja', 'ID', 'Crédito do vídeo', 'Status']);
    aba.setFrozenRows(1);
  }
  return aba;
}

function criarGatilhoReels() {
  ScriptApp.getProjectTriggers().filter(t => t.getHandlerFunction() === 'importarReels').forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('importarReels').timeBased().onMonthDay(20).atHour(15).create();
}
