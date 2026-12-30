/**
 * EVENTOS PET (30/12/2026, pedido da Mariana). Arquivo "NoticiasCard.gs" no "Plantão – Automações".
 * Procura todo dia qualquer evento, ação, lei, programa ou projeto que ajude animais, público OU privado
 * (prefeitura, escola, faculdade, ONG, shopping, empresa): consulta e castração grátis, vacina, doação de ração, feira de adoção...
 *  8h (noticiasPet) e 11h30 (prepararNoticiaCard): busca, lê a matéria, confere os fatos, acha o @ de quem promove e põe na fila.
 *  12h: o GitHub desenha os cards.  13h30 (publicarNoticiaCard): os cards entram nos posts. Sem card = post cancelado.
 * Até EV_MAX posts por dia. O post de evento não conta no limite de 2 posts por dia.
 */
const NC_JSON_ID = '1aOBIey_Lt0jIZyNXYNwMGRSNR1EAbtS8';
const NC_REPO = 'interesseirosdeplantao-source/interesseiros-reels';
const NC_PLANILHA = '1JEWE89RWq_xl0-8z8T4sksQhU451eGzOYmCFEC9MLtk';
const NC_PASTA = 'Artes de notícias (cards)';
const NC_TZ = 'America/Sao_Paulo';
const EV_MAX = 5;
const EV_HORAS = ['14:00', '15:30', '17:00', '18:30', '21:30'];
const EV_ORIGEM = 'utilidade pública';
const EV_BUSCAS = ['castração gratuita cães gatos inscrições', 'mutirão castração pets', 'castramóvel', 'vacinação antirrábica cães gatos', 'consulta veterinária gratuita pets',
  'atendimento veterinário gratuito faculdade', 'hospital veterinário público gratuito', 'feira de adoção cães gatos', 'evento adoção animais shopping', 'microchipagem gratuita cães gatos',
  'doação de ração tutores', 'banco de ração animais', 'campanha arrecadação ração animais', 'projeto cuida animais de rua', 'programa bem-estar animal prefeitura', 'lei proteção animais sancionada cães gatos',
  'ONG proteção animal evento', 'cãominhada', 'escola projeto animais abandonados', 'ação solidária pet empresa', 'curso gratuito tutores cães', 'SAMU animal cidade', 'casinhas comedouros animais de rua', 'encontro pet gratuito'];

function prepararNoticiaCard() { eventosPet(); }

function eventosPet() {
  const ini = Date.now(), hoje = Utilities.formatDate(new Date(), NC_TZ, 'dd/MM/yyyy');
  const ss = SpreadsheetApp.openById(NC_PLANILHA), shN = ss.getSheetByName('Notícias'), fila = ss.getSheetByName('Fila de publicação');
  const linhas = shN.getLastRow() > 1 ? shN.getRange(2, 1, shN.getLastRow() - 1, 12).getDisplayValues() : [];
  const usadas = {}; linhas.forEach(l => { usadas[l[6]] = 1; });
  const recentes = linhas.slice(-60).map(l => l[1] + ' (' + l[2] + ')').join('; ');
  const horas = evHorasLivres_(fila, hoje);
  if (!horas.length) { ncLog_('eventos: o dia já está completo'); return; }

  // 1) manchetes de vários lugares
  const cands = evCandidatas_(usadas);
  if (!cands.length) { ncLog_('eventos: nenhuma manchete nova'); return; }
  const esc = ncJson_('{"r":' + (ncGemini_('Hoje é ' + hoje + '. Escolha manchetes para um perfil que divulga coisas que AJUDAM ANIMAIS (cães e gatos) no Brasil.\n' +
    'SERVE qualquer evento, ação, lei, programa, projeto, serviço ou campanha, público ou privado (prefeitura, governo, escola, faculdade, ONG, igreja, shopping, clínica, empresa): consulta ou exame grátis, castração, vacina, microchip, doação de ração, banco de ração, feira de adoção, cãominhada, encontro pet, curso, hospital público, lei nova.\n' +
    'NÃO SERVE: crime, maus-tratos, morte, acidente, resgate de um animal só, história de uma pessoa, vaquinha ou Pix para pessoa física, celebridade, venda de produto, outro país, assunto que não é cão/gato.\n' +
    'Se duas manchetes falam da mesma coisa, escolha só uma. Já publicamos (não repita): ' + recentes + '\n' +
    'Responda SÓ uma lista JSON com os números, da mais útil para a menos útil, no máximo 14: [3,7]\n\n' + cands.map((c, i) => i + ' | ' + c.titulo + ' | ' + c.fonte + ' | ' + c.desc.slice(0, 140)).join('\n')).match(/\[[\d,\s]*\]/) || ['[]'])[0] + '}');
  const ordem = (esc && esc.r || []).filter(i => cands[i]).slice(0, 14);

  // 2) lê e confere cada matéria
  let feitos = 0; const fora = [];
  for (const i of ordem) {
    if (!horas.length || Date.now() - ini > 230000) break;
    const c = cands[i], texto = ncTexto_(c.url);
    if (texto.length < 350) { fora.push('sem texto'); continue; }
    const n = evLer_(c, texto, hoje), motivo = evConferir_(n, c, texto, hoje);
    if (motivo) { fora.push(motivo + ' [' + c.titulo.slice(0, 40) + ']'); continue; }
    const contas = evContas_(n, texto);
    const chave = Utilities.formatDate(new Date(), NC_TZ, 'yyyy-MM-dd') + '-' + (evQuantosHoje_(fila, hoje) + 1);
    n.data = hoje; n.arquivo = chave; n.fonte = c.fonte + ' (' + Utilities.formatDate(c.data, NC_TZ, 'dd/MM/yyyy') + ')';
    evSalvarJson_(n, hoje);
    const legenda = evLegenda_(n, c, contas), hora = horas.shift();
    fila.appendRow([hoje, hora, 'IG+FB', 'feed', 'card:' + chave, legenda, 'agendado', '', EV_ORIGEM, JSON.stringify({ collab: contas.filter(x => x.convidar).map(x => x.user).slice(0, 2), tags: contas.map(x => x.user).slice(0, 5) })]);
    shN.appendRow([hoje, n.titulo, n.local, n.subtitulo, '', c.fonte, c.url, contas.map(x => '@' + x.user).join(' '), legenda, '', '', 'agendada ' + hora]);
    SpreadsheetApp.flush(); feitos++;
  }
  ncLog_('eventos: ' + cands.length + ' manchetes, ' + ordem.length + ' escolhidas, ' + feitos + ' na fila' + (fora.length ? '; fora: ' + fora.join(' | ') : ''));
}

/* ---------- busca ---------- */
function evCandidatas_(usadas) {
  const lim = Date.now() - 8 * 864e5, vistos = {}, out = [];
  const reqs = EV_BUSCAS.map(q => ({ url: 'https://www.bing.com/news/search?format=rss&cc=br&setlang=pt-br&qft=' + encodeURIComponent('interval="8"') + '&q=' + encodeURIComponent(q), muteHttpExceptions: true }));
  let rs = []; for (let k = 0; k < reqs.length; k += 8) { try { rs = rs.concat(UrlFetchApp.fetchAll(reqs.slice(k, k + 8))); } catch (e) { } Utilities.sleep(800); }
  let ruins = 0;
  rs.forEach(r => {
    try {
      XmlService.parse(r.getContentText()).getRootElement().getChild('channel').getChildren('item').forEach(it => {
        const l0 = it.getChildText('link') || '', m = l0.match(/[?&]url=([^&]+)/), l = m ? decodeURIComponent(m[1]) : l0;
        const host = ((l.match(/^https?:\/\/([^\/]+)/) || [])[1] || '').replace(/^www\./, ''), d = new Date(it.getChildText('pubDate')), t = it.getChildText('title') || '';
        const kt = ncNorm_(t).slice(0, 50);
        if (!/\.br$|(^|\.)(globo|r7|uol|metropoles|acidadeon|portalr10|180graus|pensarpiaui)\.com$/.test(host) || vistos[l] || vistos[kt] || usadas[l] || isNaN(d) || d.getTime() < lim) return;
        vistos[l] = vistos[kt] = 1;
        out.push({ fonte: host, titulo: t, url: l, data: d, desc: (it.getChildText('description') || '').replace(/<[^>]+>/g, ' ') });
      });
    } catch (e) { ruins++; }
  });
  // g1 das regiões e Agência Brasil (função que já existia no Code.gs)
  try { FONTES_NOTICIAS.forEach(([fonte, rss]) => {
    try {
      XmlService.parse(UrlFetchApp.fetch(rss, { muteHttpExceptions: true }).getContentText()).getRootElement().getChild('channel').getChildren('item').forEach(it => {
        const t = it.getChildText('title') || '', l = (it.getChildText('link') || '').trim(), d = new Date(it.getChildText('pubDate')), ds = (it.getChildText('description') || '').replace(/<[^>]+>/g, ' ');
        if (!l || vistos[l] || usadas[l] || isNaN(d) || d.getTime() < lim || !PALAVRAS_PET.test(t + ' ' + ds)) return;
        vistos[l] = 1; out.push({ fonte: fonte, titulo: t, url: l, data: d, desc: ds });
      });
    } catch (e) { }
  }); } catch (e) { }
  if (ruins) ncLog_('eventos: ' + ruins + ' buscas sem resposta');
  return out.slice(0, 160);
}

/* ---------- leitura e conferência ---------- */
function evLer_(c, texto, hoje) {
  const prompt = 'Você prepara posts de utilidade para tutores de cães e gatos. Hoje é ' + hoje + '. Use SOMENTE fatos escritos na matéria; não complete nada. ' +
    'Escreva números, horários e datas EXATAMENTE como na matéria. Se faltar uma informação, não crie a seção dela.\nResponda SÓ um JSON:\n' +
    '{"serve":true/false,"motivo":"até 8 palavras, se false",' +
    ' (serve = true para QUALQUER serviço, programa, projeto, lei, auxílio a protetores ou ONGs, banco ou doação de ração, vacina, castração, consulta, feira de adoção ou campanha, público ou privado, mesmo que já exista há tempo ou que a matéria faça um balanço, desde que continue valendo. ' +
    'serve = false SÓ se: era evento de data única e a data já passou; é a história de um animal só; é crime; é vaquinha ou Pix para pessoa física; ou não envolve cães nem gatos)' +
    '"ultimo_dia":"dd/mm/aaaa do último dia do evento, ou vazio se é contínuo ou é lei",' +
    '"cidade":"cidade","uf":"UF","titulo":"até 42 caracteres, direto","destaque":"1 ou 2 palavras do título","subtitulo":"até 110 caracteres",' +
    '"secoes":[{"rotulo":"UM destes: Quando | Onde | Como participar | Quem pode | Tenha em mãos | O que é | Quem promove | Atenção","texto":"até 150 caracteres"}] (2 a 4, na ordem mais útil),' +
    '"resumo":"2 ou 3 frases para a legenda","tema":"uma palavra sem espaço: castracao | vacinacao | adocao | consultagratuita | racaosolidaria | leianimal | eventopet | bemestaranimal",' +
    '"promotores":[{"nome":"nome oficial de quem realiza ou apoia, como está na matéria (prefeitura, escola, ONG, shopping, clínica, empresa)","papel":"realiza | apoia | local"}] (até 4, quem realiza primeiro),' +
    '"trechos":["2 a 3 frases copiadas exatamente da matéria que comprovam data, local e serviço"]}\n\nTÍTULO: ' + c.titulo + '\nTEXTO:\n' + texto.slice(0, 7000);
  for (let t = 0; t < 2; t++) { try { const n = ncJson_(ncGemini_(prompt)); if (n && (n.serve === false || (n.titulo && n.secoes))) return n; } catch (e) { } Utilities.sleep(4000); }
  return null;
}

function evConferir_(n, c, texto, hoje) {
  if (!n) return 'IA sem resposta';
  if (!n.serve) return 'não serve: ' + String(n.motivo || '').slice(0, 60);
  if (!n.secoes || n.secoes.length < 2) return 'poucas informações';
  // serviço ou evento sem dizer onde, quando ou como participar não ajuda ninguém (lei pode)
  if (!/lei/.test(n.tema || '') && !n.secoes.some(s => /^(Quando|Onde|Como participar)$/.test(s.rotulo))) return 'não diz onde nem como participar';
  const p = s => { const m = String(s || '').match(/(\d{1,2})\/(\d{1,2})\/(\d{4})/); return m ? new Date(+m[3], +m[2] - 1, +m[1]).getTime() : 0; };
  if (p(n.ultimo_dia) && p(n.ultimo_dia) < p(hoje)) return 'já passou';
  const txt = ncNorm_(c.titulo + ' ' + texto);
  const tr = [].concat(n.trechos || []).filter(t => String(t).length > 20);
  if (!tr.length || tr.filter(t => txt.indexOf(ncNorm_(t).replace(/[.…]+$/, '')) >= 0).length < 1) return 'sem prova no texto';
  const tudo = [n.titulo, n.subtitulo, n.resumo].concat(n.secoes.map(s => s.texto)).join(' ');
  const falso = (tudo.match(/\d+(?:[.,:h]\d+)*/g) || []).find(x => txt.indexOf(ncNorm_(x)) < 0 && txt.indexOf(ncNorm_(x.replace('h', ':'))) < 0);
  if (falso) return 'número "' + falso + '" não está na matéria';
  if (n.cidade && txt.indexOf(ncNorm_(n.cidade)) < 0) return 'cidade não está na matéria';
  n.promotores = [].concat(n.promotores || []).filter(x => x && x.nome && txt.indexOf(ncNorm_(x.nome).split(' ')[0]) >= 0).slice(0, 4);
  n.promotores.forEach(x => { if (ncNorm_(x.nome) === ncNorm_(n.cidade) || /^prefeitura( municipal)?$/.test(ncNorm_(x.nome))) x.nome = 'Prefeitura de ' + n.cidade; });
  ['titulo', 'subtitulo', 'resumo'].forEach(k => { n[k] = String(n[k] || '').replace(/toxidade/gi, 'toxicidade'); });
  n.local = [n.cidade, n.uf].filter(Boolean).join(' · ');
  return '';
}

/* ---------- quem marcar: só conta profissional confirmada na API do Instagram ---------- */
function evContas_(n, texto) {
  const ss = SpreadsheetApp.openById(NC_PLANILHA);
  let sh = ss.getSheetByName('Instituições');
  if (!sh) { sh = ss.insertSheet('Instituições'); sh.appendRow(['Instituição', 'Cidade', 'Instagram (sem @)', 'Nome no perfil', 'Seguidores', 'Conferido em', 'Último convite', 'Observação']); sh.setFrozenRows(1); }
  const tab = sh.getDataRange().getDisplayValues(), out = [], hoje = Utilities.formatDate(new Date(), NC_TZ, 'dd/MM/yyyy');
  const noTexto = (texto.match(/@([a-z0-9._]{4,30})/gi) || []).map(x => x.slice(1).toLowerCase().replace(/\.$/, '')).filter(x => !/\.(com|br|org|gov)/.test(x));
  n.promotores.forEach(pr => {
    try {
      const ja = tab.findIndex((l, i) => i && ncNorm_(l[0]) === ncNorm_(pr.nome) && ncNorm_(l[1]) === ncNorm_(n.cidade));
      let user = '', linha = 0;
      if (ja > 0) { user = tab[ja][2].replace('@', '').trim(); linha = ja + 1; if (!user) return; }
      else {
        const pal = noTexto.concat(evPalpites_(pr.nome, n.cidade, n.uf)).filter((x, i, a) => a.indexOf(x) === i).slice(0, 12);
        let achou = null; for (const u of pal) { const d = evPerfil_(u); if (d && evBate_(d, pr.nome, n.cidade)) { achou = d; break; } }
        sh.appendRow([pr.nome, n.cidade, achou ? achou.username : '', achou ? achou.name : '', achou ? achou.followers_count : '', hoje, '', achou ? '' : 'não achei com certeza; pode preencher à mão']);
        linha = sh.getLastRow(); if (!achou) return; user = achou.username;
      }
      if (out.some(x => x.user === user)) return;
      // anti-spam: convite de colaborador para a mesma conta no máximo 1 vez a cada 7 dias
      const m = String(ja > 0 ? tab[ja][6] : '').match(/(\d{2})\/(\d{2})\/(\d{4})/), ult = m ? new Date(+m[3], +m[2] - 1, +m[1]).getTime() : 0;
      const convidar = pr.papel !== 'local' && Date.now() - ult > 7 * 864e5;
      if (convidar) sh.getRange(linha, 7).setValue(hoje);
      out.push({ user: user, nome: pr.nome, convidar: convidar });
    } catch (e) { ncLog_('conta de ' + pr.nome + ': ' + e.message); }
  });
  return out;
}

function evPalpites_(nome, cidade, uf) {
  const s = x => ncNorm_(x).replace(/[^a-z0-9]/g, ''), c = s(cidade), u = s(uf), n = s(nome), base = [];
  if (/prefeitura|secretaria|municip/i.test(nome)) base.push('prefeiturade' + c, 'prefeitura' + c, 'pref' + c, 'prefeiturade' + c + u, 'prefeitura' + c + u, 'prefeituramunicipalde' + c, c + 'oficial', 'prefeitura.' + c, 'prefeitura_' + c, 'prefeitura' + u);
  let ia = [];
  try {
    const j = ncGemini_('Qual é o usuário do Instagram OFICIAL de "' + nome + '"' + (cidade ? ', de ' + cidade + '/' + uf + ', Brasil' : '') + '? Dê até 6 possibilidades, da mais provável para a menos. Responda SÓ uma lista JSON de usuários sem @: ["a","b"]').match(/\[[\s\S]*\]/);
    ia = JSON.parse(j ? j[0] : '[]').map(x => String(x).toLowerCase().replace(/[^a-z0-9._]/g, ''));
  } catch (e) { }
  return ia.concat(base, [n, n + c, n + u, n + 'oficial']).filter(x => x.length >= 4 && x.length <= 30);
}

function evPerfil_(user) {
  const p = PropertiesService.getScriptProperties();
  const r = UrlFetchApp.fetch('https://graph.facebook.com/v23.0/' + p.getProperty('META_IG_ID') + '?fields=' + encodeURIComponent('business_discovery.username(' + user + '){username,name,biography,website,followers_count,media_count}') +
    '&access_token=' + encodeURIComponent(p.getProperty('META_PAGE_TOKEN')), { muteHttpExceptions: true });
  const j = JSON.parse(r.getContentText() || '{}');
  EV_ERRO = j.error ? j.error.code + ' ' + j.error.message : '';
  return j.business_discovery || null;
}
let EV_ERRO = '';

/** O perfil é mesmo da instituição? As palavras do nome e a cidade precisam aparecer no perfil. */
function evBate_(d, nome, cidade) {
  const perfil = ncNorm_([d.name, d.username, d.biography, d.website].join(' ')), junto = perfil.replace(/[^a-z0-9]/g, '');
  const comuns = /^(de|da|do|das|dos|e|a|o|em|para|municipal|municipio|secretaria|oficial|associacao|grupo|instituto|ong|projeto|clinica|colegio|escola|faculdade|universidade|shopping|prefeitura|centro)$/;
  const cid = ncNorm_(cidade), pal = ncNorm_(nome).split(/[^a-z0-9]+/).filter(x => x.length > 2), fortes = pal.filter(x => !comuns.test(x) && cid.split(' ').indexOf(x) < 0);
  const temCidade = !cid || junto.indexOf(cid.replace(/[^a-z0-9]/g, '')) >= 0;
  if ((d.followers_count || 0) < 200 || (d.media_count || 0) < 10) return false;
  if (/prefeitura|secretaria|municip/.test(ncNorm_(nome))) return temCidade && /prefeitura|pref|governo municipal|municipio/.test(ncNorm_(d.name + ' ' + d.username + ' ' + d.biography)) && !/\bfa\b|humor|noticias|vagas|vereador/.test(perfil);
  if (!fortes.length) return false;
  const ok = fortes.filter(x => junto.indexOf(x) >= 0).length / fortes.length;
  // sem a cidade no perfil: só nome próprio, sem "colégio/shopping/hospital..." (que existem em várias cidades), e conta grande
  const varias = /colegio|escola|shopping|faculdade|clinica|igreja|hospital|centro|camara|sesc|senac/.test(ncNorm_(nome));
  const noNome = fortes.every(x => ncNorm_(d.name + ' ' + d.username).replace(/[^a-z0-9]/g, '').indexOf(x) >= 0);
  return ok >= 0.99 && (temCidade || (!varias && noNome && d.followers_count >= 5000));
}

/* ---------- legenda ---------- */
function evLegenda_(n, c, contas) {
  const tag = s => '#' + String(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').split(/[^A-Za-z0-9]+/).filter(Boolean).map(w => w[0].toUpperCase() + w.slice(1)).join('');
  const icone = { Quando: '📅', Onde: '📍', 'Como participar': '✅', 'Quem pode': '🐾', 'Tenha em mãos': '📄', 'O que é': 'ℹ️', 'Atenção': '⚠️' };
  const prom = n.promotores.map(p => { const k = contas.find(x => x.nome === p.nome); return p.nome + (k ? ' (@' + k.user + ')' : ''); });
  // o Instagram aceita no máximo 5 hashtags: marca, cidade, instituição, tema e segunda instituição (ou estado)
  const tags = ['#interesseirosdeplantao', n.cidade && tag(n.cidade)].concat(n.promotores.slice(0, 1).map(p => tag(p.nome)), n.tema && '#' + ncNorm_(n.tema).replace(/[^a-z0-9]/g, ''), n.promotores[1] ? tag(n.promotores[1].nome) : (n.uf ? '#Pets' + n.uf : ''))
    .filter(t => t && t.length > 2 && t.length <= 45).filter((t, i, a) => a.map(x => x.toLowerCase()).indexOf(t.toLowerCase()) === i).slice(0, 5);
  return '🚨 ATENÇÃO, ' + (n.cidade ? n.cidade.toUpperCase() : 'TUTORES') + '!\n' + n.titulo + '\n\n' + n.resumo + '\n\n' +
    n.secoes.filter(s => s.rotulo !== 'Quem promove').map(s => (icone[s.rotulo] || '•') + ' ' + s.rotulo + ': ' + s.texto).join('\n') +
    (prom.length ? '\n🤝 Quem promove: ' + prom.join(', ') : '') +
    '\n\nConhece alguém da região? Manda este post 💛\nConfira os detalhes com a organização antes de sair de casa.\nFonte: ' + c.fonte + ', ' + Utilities.formatDate(c.data, NC_TZ, 'dd/MM/yyyy') + '\n\n' + tags.join(' ');
}

/* ---------- fila e cards ---------- */
function evHorasLivres_(fila, hoje) {
  const v = fila.getDataRange().getDisplayValues().filter(l => l[0] === hoje && /agendado|publicado|metricool/i.test(l[6]));
  const ev = v.filter(l => l[8] === EV_ORIGEM && /feed/i.test(l[3])), agora = Utilities.formatDate(new Date(Date.now() + 45 * 60000), NC_TZ, 'HH:mm');
  const m = x => { const p = String(x).split(':'); return +p[0] * 60 + +p[1]; };
  return EV_HORAS.filter(h => h > agora && !v.some(l => !/story/i.test(l[3]) && Math.abs(m(l[1]) - m(h)) < 25)).slice(0, Math.max(0, EV_MAX - ev.length));
}

function evQuantosHoje_(fila, hoje) { return fila.getDataRange().getDisplayValues().filter(l => l[0] === hoje && /^card:/.test(l[4]) || (l[0] === hoje && l[8] === EV_ORIGEM)).length; }

function evSalvarJson_(n, hoje) {
  const f = DriveApp.getFileById(NC_JSON_ID);
  let j = {}; try { j = JSON.parse(f.getBlob().getDataAsString()); } catch (e) { }
  const lista = j.lista && j.data === hoje ? j.lista : [];
  lista.push({ data: n.data, arquivo: n.arquivo, local: n.local.toUpperCase(), titulo: n.titulo, destaque: n.destaque, subtitulo: n.subtitulo, secoes: n.secoes, fonte: n.fonte });
  f.setContent(JSON.stringify({ data: hoje, lista: lista }));
}

function publicarNoticiaCard() {
  const dia = Utilities.formatDate(new Date(), NC_TZ, 'dd/MM/yyyy');
  const fila = SpreadsheetApp.openById(NC_PLANILHA).getSheetByName('Fila de publicação');
  const posts = fila.getDataRange().getDisplayValues().map((l, i) => ({ n: i + 1, l: l })).filter(x => (x.l[0] === dia || x.l[4].indexOf('/') > 0) && /^card:/.test(x.l[4]) && /agendado/i.test(x.l[6]));
  if (!posts.length) { ncLog_('nenhum card para colocar hoje'); return; }
  const it = DriveApp.getFoldersByName(NC_PASTA), pasta = it.hasNext() ? it.next() : DriveApp.createFolder(NC_PASTA);
  posts.forEach(x => {
    const cams = x.l[4].replace('card:', '').split(',').map(c => c.trim()), cam = cams[0];   // com "/" = caminho no GitHub; vários separados por vírgula = carrossel
    const rs = cams.map(c => UrlFetchApp.fetch('https://raw.githubusercontent.com/' + NC_REPO + '/main/' + (c.indexOf('/') > 0 ? c : 'noticias/' + c) + '.png?t=' + Date.now(), { muteHttpExceptions: true }));
    if (rs.some(r => r.getResponseCode() !== 200)) {
      fila.getRange(x.n, 7, 1, 2).setValues([['cancelado', 'o card não ficou pronto']]); ncLog_('linha ' + x.n + ': card não ficou pronto, post cancelado'); return;
    }
    const ids = rs.map((r, k) => {
      const arq = pasta.createFile(r.getBlob().setName('noticia-' + cams[k].split('/').pop() + '.png'));
      arq.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
      return arq.getId();
    });
    fila.getRange(x.n, 5).setValue(ids.join('\n'));
    ncLog_('linha ' + x.n + ': ' + ids.length + ' arte(s) no post de ' + x.l[0] + ' ' + x.l[1]);
    // 1 notícia por dia também sai no story, às 16h ou 19h (pedido da Mariana 30/12)
    if (x.l[8] === EV_ORIGEM && /feed/i.test(x.l[3])) evStory_(fila, dia, cam, pasta);
  });
}

function evStory_(fila, dia, cam, pasta) {
  const v = fila.getDataRange().getDisplayValues().filter(l => l[0] === dia && /story/i.test(l[3]) && !/cancelado/i.test(l[6]));
  if (v.some(l => l[8] === EV_ORIGEM)) return;
  const agora = Utilities.formatDate(new Date(Date.now() + 10 * 60000), NC_TZ, 'HH:mm'), hora = ['16:00', '19:00'].find(h => h > agora);
  if (!hora) return;
  const r = UrlFetchApp.fetch('https://raw.githubusercontent.com/' + NC_REPO + '/main/' + (cam.indexOf('/') > 0 ? cam : 'noticias/' + cam) + '-story.png?t=' + Date.now(), { muteHttpExceptions: true });
  if (r.getResponseCode() !== 200) return;
  const a = pasta.createFile(r.getBlob().setName('noticia-' + cam.split('/').pop() + '-story.png'));
  a.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
  fila.appendRow([dia, hora, 'IG+FB', 'story', a.getId(), '', 'agendado', '', EV_ORIGEM]);
  ncLog_('story da notícia às ' + hora + ': ' + cam);
}

function criarGatilhosNoticiaCard() {
  ScriptApp.getProjectTriggers().filter(t => ['prepararNoticiaCard', 'publicarNoticiaCard'].indexOf(t.getHandlerFunction()) >= 0).forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('prepararNoticiaCard').timeBased().everyDays(1).atHour(11).nearMinute(30).inTimezone(NC_TZ).create();
  ScriptApp.newTrigger('publicarNoticiaCard').timeBased().everyDays(1).atHour(13).nearMinute(30).inTimezone(NC_TZ).create();
}

/** Teste (não publica nada): confere se a API acha e reconhece contas oficiais. */
function testarContas() {
  const casos = [['Prefeitura de Barueri', 'Barueri', 'SP'], ['Prefeitura de Belo Horizonte', 'Belo Horizonte', 'MG'], ['Colégio Santo Agostinho', 'Belo Horizonte', 'MG'], ['UFMG', 'Belo Horizonte', 'MG'], ['Ampara Animal', 'São Paulo', 'SP']];
  ncLog_('teste contas: ' + casos.map(c => {
    const t = []; let ok = '';
    for (const u of evPalpites_(c[0], c[1], c[2]).slice(0, 10)) { const d = evPerfil_(u); t.push(u + (d ? '' : 'x')); if (d && evBate_(d, c[0], c[1])) { ok = '@' + d.username + ' (' + d.name + ')'; break; } }
    return c[0] + ' => ' + (ok || 'nenhuma: ' + t.slice(0, 4).join(',') + ' ' + EV_ERRO.slice(0, 60));
  }).join(' | '));
}

/* ---------- ajudantes ---------- */
function ncNorm_(s) { return String(s == null ? '' : s).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[“”"'‘’]/g, '').replace(/\s+/g, ' ').trim(); }

function ncTexto_(url) {
  try {
    const h = UrlFetchApp.fetch(url, { muteHttpExceptions: true, followRedirects: true, headers: { 'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131 Safari/537.36' } }).getContentText();
    return (h.match(/<(p|li|h2|h3)[\s>][\s\S]*?<\/\1>/gi) || []).map(p => p.replace(/<[^>]+>/g, '')).filter(x => x.length > 15).join('\n')
      .replace(/&nbsp;/g, ' ').replace(/&quot;/g, '"').replace(/&#39;|&#039;|&#8217;/g, "'").replace(/&#8220;|&#8221;|&ldquo;|&rdquo;/g, '"').replace(/&#8211;|&ndash;/g, '–').replace(/&amp;/g, '&').replace(/[ \t]+/g, ' ').trim();
  } catch (e) { return ''; }
}

function ncGemini_(prompt) {
  const chave = PropertiesService.getScriptProperties().getProperty('GEMINI_KEY');
  const body = { contents: [{ role: 'user', parts: [{ text: prompt }] }], generationConfig: { temperature: 0.1 } };
  for (const m of ['gemini-flash-lite-latest', 'gemini-flash-lite-latest', 'gemini-flash-latest']) {
    const r = UrlFetchApp.fetch('https://generativelanguage.googleapis.com/v1beta/models/' + m + ':generateContent',
      { method: 'post', contentType: 'application/json', muteHttpExceptions: true, headers: { 'x-goog-api-key': chave }, payload: JSON.stringify(body) });
    if (r.getResponseCode() === 200) { const c = (JSON.parse(r.getContentText()).candidates || [])[0]; return c && c.content && c.content.parts ? c.content.parts.map(p => p.text || '').join('') : ''; }
    Utilities.sleep(r.getResponseCode() === 429 ? 12000 : 3000);
  }
  return '';
}

function ncJson_(t) {
  const s = String(t || ''), i = s.indexOf('{'), j = s.lastIndexOf('}');
  if (i < 0 || j < 0) return null;
  try { return JSON.parse(s.slice(i, j + 1)); } catch (e) { return null; }
}

function ncLog_(msg) {
  try { SpreadsheetApp.openById(NC_PLANILHA).getSheetByName('Log').appendRow([Utilities.formatDate(new Date(), NC_TZ, 'dd/MM/yyyy HH:mm'), 'noticiaCard', String(msg).slice(0, 900)]); } catch (e) { }
}
