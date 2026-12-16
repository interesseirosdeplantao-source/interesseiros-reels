/**
 * Reels automáticos – importa os vídeos montados pelo GitHub para o Drive e a planilha.
 * Colar como arquivo novo "Reels.gs" no projeto "Plantão – Automações".
 * Rodar uma vez criarGatilhoReels() para agendar (todo dia por volta das 15h; só importa o que é novo).
 */
const REELS_REPO = 'interesseirosdeplantao-source/interesseiros-reels';
const REELS_PLANILHA = '1JEWE89RWq_xl0-8z8T4sksQhU451eGzOYmCFEC9MLtk';
const REELS_ABA = 'Reels prontos';
const REELS_PASTA = 'Reels prontos (automáticos)';
// pacotes de teste de 16/12 (não importar; o 1625 tinha 1 produto por vídeo)
const REELS_IGNORAR = ['reels-2026-12-16-1606', 'reels-2026-12-16-1610', 'reels-2026-12-16-1612', 'reels-2026-12-16-1625'];

function importarReels() {
  const props = PropertiesService.getScriptProperties();
  const jaImportados = JSON.parse(props.getProperty('REELS_IMPORTADOS') || '[]');
  const ignorar = jaImportados.concat(REELS_IGNORAR);
  const resp = UrlFetchApp.fetch('https://api.github.com/repos/' + REELS_REPO + '/releases?per_page=10',
    { muteHttpExceptions: true, headers: { Accept: 'application/vnd.github+json' } });
  if (resp.getResponseCode() !== 200) throw new Error('GitHub respondeu ' + resp.getResponseCode());
  const releases = JSON.parse(resp.getContentText()).filter(r => ignorar.indexOf(r.tag_name) < 0).reverse();
  if (!releases.length) { Logger.log('Nada novo.'); return; }

  const pasta = pastaReels_();
  const aba = abaReels_();
  const inicio = Date.now();
  for (const rel of releases) {
    const assets = {};
    rel.assets.forEach(a => assets[a.name] = a);
    if (!assets['legendas.csv']) continue;
    const linhas = Utilities.parseCsv(baixarAsset_(assets['legendas.csv']).getDataAsString('UTF-8'));
    const it = pasta.getFoldersByName(rel.tag_name);
    const sub = it.hasNext() ? it.next() : pasta.createFolder(rel.tag_name);
    let faltou = false;
    for (const l of linhas.slice(1)) {
      if (Date.now() - inicio > 5 * 60 * 1000) { Logger.log('Tempo quase no limite: continua na próxima rodada.'); return; }
      const [arquivo, legenda, produto, loja, id, credito] = l;
      if (!assets[arquivo] || sub.getFilesByName(arquivo).hasNext()) continue;  // já importado
      try {
        const f = sub.createFile(baixarAsset_(assets[arquivo]).setName(arquivo));
        f.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
        aba.appendRow([new Date(), rel.tag_name, arquivo, f.getUrl(), legenda, produto, loja, id, credito, 'pronto (falta música)']);
      } catch (e) {
        faltou = true;
        Logger.log('Falhou ' + arquivo + ': ' + e.message + ' (tenta de novo na próxima rodada)');
      }
    }
    if (!faltou) {
      jaImportados.push(rel.tag_name);
      props.setProperty('REELS_IMPORTADOS', JSON.stringify(jaImportados.slice(-24)));
    }
  }
}

/** Baixa um arquivo do pacote pela API do GitHub, com 3 tentativas. */
function baixarAsset_(asset) {
  let ultimo;
  for (let t = 0; t < 3; t++) {
    try {
      const r = UrlFetchApp.fetch(asset.url, { muteHttpExceptions: true, followRedirects: true,
        headers: { Accept: 'application/octet-stream' } });
      if (r.getResponseCode() === 200) return r.getBlob();
      ultimo = new Error('HTTP ' + r.getResponseCode());
    } catch (e) { ultimo = e; }
    Utilities.sleep(3000 * (t + 1));
  }
  throw ultimo;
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
  ScriptApp.newTrigger('importarReels').timeBased().everyDays(1).atHour(15).create();  // todo dia: importa o que for novo e repete o que falhou
}
