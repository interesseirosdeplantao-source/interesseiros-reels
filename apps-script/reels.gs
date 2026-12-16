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
  // lista de pacotes publicada no próprio repositório (não usa a API do GitHub, que bloqueia o Google por limite)
  const lista = baixar_('https://raw.githubusercontent.com/' + REELS_REPO + '/main/pacotes.json?t=' + Date.now()).getDataAsString();
  const releases = JSON.parse(lista).map(p => ({ tag_name: p.tag })).filter(r => ignorar.indexOf(r.tag_name) < 0);
  if (!releases.length) { Logger.log('Nada novo.'); return; }

  const pasta = pastaReels_();
  const aba = abaReels_();
  const inicio = Date.now();
  for (const rel of releases) {
    const base = 'https://github.com/' + REELS_REPO + '/releases/download/' + rel.tag_name + '/';
    const linhas = Utilities.parseCsv(baixar_(base + 'legendas.csv').getDataAsString('UTF-8'));
    const it = pasta.getFoldersByName(rel.tag_name);
    const sub = it.hasNext() ? it.next() : pasta.createFolder(rel.tag_name);
    let faltou = false;
    for (const l of linhas.slice(1)) {
      if (Date.now() - inicio > 5 * 60 * 1000) { Logger.log('Tempo quase no limite: continua na próxima rodada.'); return; }
      const [arquivo, legenda, produto, loja, id, credito] = l;
      if (!arquivo || sub.getFilesByName(arquivo).hasNext()) continue;  // já importado
      try {
        const f = sub.createFile(baixar_(base + arquivo).setName(arquivo));
        f.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
        aba.appendRow([new Date(), rel.tag_name, arquivo, f.getUrl(), legenda, produto, loja, id, credito, l[6] === 'sim' ? 'pronto (falta música; marcar "feito com IA")' : 'pronto (falta música)']);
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

/** Baixa um arquivo com até 4 tentativas. */
function baixar_(url) {
  let ultimo;
  for (let t = 0; t < 4; t++) {
    try {
      const r = UrlFetchApp.fetch(url, { muteHttpExceptions: true, followRedirects: true });
      if (r.getResponseCode() === 200) return r.getBlob();
      ultimo = new Error('HTTP ' + r.getResponseCode() + ' em ' + url);
    } catch (e) { ultimo = e; }
    Utilities.sleep(4000 * (t + 1));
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
