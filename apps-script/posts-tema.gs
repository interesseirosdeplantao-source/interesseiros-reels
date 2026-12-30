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
  const vagasC = [], vagasF = [], vagasS = [], vagasP = [];
  dias.forEach((d, i) => {
    const futuro = h => i > 0 || h > agora;
    if (!d.story && futuro('12:00')) vagasS.push([d, '12:00']);
    if (d.semana === 6 && !d.pet && futuro('18:00')) vagasP.push([d, '18:00']);   // "seu pet aqui": só sábado (pedido da Mariana 30/12)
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
    if (p.tipo === 'pet') {
      if (!vagasP.length) return;
      const v = vagasP.shift();
      ptFila_(fila, [v[0].data, v[1], 'IG+FB', 'story', ptSalvar_(pasta, ptBlob_(pac, p.story), pac + '-' + p.story), '', 'agendado', '', 'seu pet']);
      feito.story++; return;
    }
    const vagas = p.tipo === 'carrossel' ? vagasC : vagasF;
    const querStory = p.story && vagasS.length;
    if (!vagas.length && !querStory) return;
    const capa = ptBlob_(pac, p.slides[0]);
    if (p.revisar !== false && !ptCapaBoa_(capa, p.ia !== false)) { fora.push(p.tema + ' (' + PT_MOTIVO + ')'); return; }
    if (vagas.length) {
      const v = vagas.shift();
      const ids = p.slides.map((n, k) => ptSalvar_(pasta, k ? ptBlob_(pac, n) : capa, pac + '-' + n));
      ptFila_(fila, [v[0].data, v[1], 'IG+FB', p.tipo, ids.join('\n'), p.legenda, 'agendado', '', p.tipo === 'feed' ? 'posts da semana' : 'post tema (GitHub, feito com IA)']);
      feito[p.tipo]++;
    }
    if (querStory) {
      const s = vagasS.pop();   // do fim para o começo: o story não repete o post do mesmo dia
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
      horas: do_dia.filter(l => /feed|carrossel|reels/i.test(l[3]) && l[8] !== 'utilidade pública').map(l => l[1]),
      story: do_dia.some(l => /story/i.test(l[3]) && /^12:0/.test(l[1])),
      pet: do_dia.some(l => /story/i.test(l[3]) && l[8] === 'seu pet'),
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

/**
 * DOIS revisores (pedido da Mariana, 30/12). A arte só entra na fila se os dois aprovarem.
 *  1) Anatomia: conta rabos, traseiras, cabeças e compara o lado do peito com o lado da cabeça.
 *  2) Olho de dono: procura o que uma pessoa estranharia ao ver o bicho.
 * Arte com IA: sem resposta do Gemini = reprovada. Foto real: sem resposta = passa.
 */
const PT_REVISORES = [
  'Você é veterinário e perito em imagens falsas. A foto dentro desta arte foi gerada por IA e costuma ter erro de anatomia. Ignore textos e botões. ' +
  'Examine o animal parte por parte, seguindo o contorno do corpo da cabeça até o rabo, e responda SÓ um JSON: ' +
  '{"cabecas":n,"rabos":n (conte cada ponta de rabo, inclusive uma que apareça do lado oposto do corpo),"traseiras":n (quantas ancas/quadris; duas ancas em lados opostos do peito = 2),' +
  '"patas_dianteiras":n,"patas_traseiras":n,"peito_aponta":"esquerda|direita|frente","focinho_aponta":"esquerda|direita|frente",' +
  '"pescoco_torcido":true/false (true se o peito aponta para um lado e o focinho para o lado oposto),"rosto_visivel":true/false,"partes_intimas":true/false,"pessoa":true/false,"outro_animal":true/false (true se aparece galinha, cavalo ou qualquer bicho que não seja cachorro nem gato)}',
  'Você é a dona exigente de um perfil de pets. Esta arte tem um animal feito por IA e você NÃO quer passar vergonha com bicho deformado. Ignore textos e botões. ' +
  'Primeiro descreva em 2 frases a posição do corpo: onde está a cabeça, para que lado vai o tronco, onde estão a anca e o rabo. Depois procure: corpo duplicado (tronco saindo para os dois lados), dois rabos, ' +
  'pescoço virado ao contrário do peito, pata que não se liga ao corpo, monte de dedos ou patas embolado, corpo comprido demais, sem cabeça, partes íntimas aparecendo. ' +
  'Última linha: "NOTA: x" de 0 a 10 para o quanto o corpo parece de um animal de verdade.',
];

function ptGemini_(texto, blob, modelos) {
  const chave = PropertiesService.getScriptProperties().getProperty('GEMINI_KEY');
  const corpo = { contents: [{ role: 'user', parts: [{ inline_data: { mime_type: blob.getContentType(), data: Utilities.base64Encode(blob.getBytes()) } }, { text: texto }] }], generationConfig: { temperature: 0 } };
  for (const m of modelos || ['gemini-flash-lite-latest', 'gemini-flash-lite-latest', 'gemini-flash-lite-latest']) {
    try {
      const r = UrlFetchApp.fetch('https://generativelanguage.googleapis.com/v1beta/models/' + m + ':generateContent',
        { method: 'post', contentType: 'application/json', muteHttpExceptions: true, headers: { 'x-goog-api-key': chave }, payload: JSON.stringify(corpo) });
      if (r.getResponseCode() === 200) return JSON.parse(r.getContentText()).candidates[0].content.parts.map(x => x.text || '').join(' ');
    } catch (e) { }
    Utilities.sleep(3000);
  }
  return '';
}

function ptCapaBoa_(blob, ia, modelos) {
  PT_MOTIVO = '';
  const a = ptGemini_(PT_REVISORES[0], blob, modelos);
  let j = null; try { j = JSON.parse(a.slice(a.indexOf('{'), a.lastIndexOf('}') + 1)); } catch (e) { }
  if (!j) { PT_MOTIVO = 'revisor 1 sem resposta'; if (ia) return false; } else {
    const erros = [];
    if (j.cabecas !== 1 || !j.rosto_visivel) erros.push('cabeça');
    if (j.rabos > 1) erros.push(j.rabos + ' rabos');
    if (j.traseiras > 1) erros.push('corpo duplicado');
    if (j.patas_dianteiras > 2 || j.patas_traseiras > 2) erros.push('pata a mais');
    const op = { esquerda: 'direita', direita: 'esquerda' };
    if (j.pescoco_torcido || (op[j.peito_aponta] && op[j.peito_aponta] === j.focinho_aponta)) erros.push('pescoço torcido');
    if (j.partes_intimas) erros.push('partes íntimas');
    if (j.pessoa) erros.push('pessoa');
    if (j.outro_animal) erros.push('outro animal');
    if (!j.rosto_visivel) erros.push('rosto escondido');
    if (!ia) { const so = erros.filter(x => ['pessoa', 'partes íntimas', 'outro animal', 'rosto escondido'].indexOf(x) >= 0); PT_MOTIVO = so.join(', '); return !so.length; }
    if (erros.length) { PT_MOTIVO = 'revisor 1: ' + erros.join(', '); return false; }
  }
  if (!ia) return true;
  const b = ptGemini_(PT_REVISORES[1], blob, modelos), nota = Number((b.match(/NOTA:\s*\**\s*(\d+)/i) || [])[1]);
  PT_MOTIVO = 'revisor 2: nota ' + nota;
  return nota >= 9;
}

/** Teste (não agenda nada). Ruins conhecidas (devem sair): idoso, carrinho, fonte, brinquedos, tapete, cama. Boas: filhote, caro-shopee. */
function testarCapas() {
  const s = 'semana-2026-12-30/', lista = ['2026-12-20/1-capa.png', s + 'carrossel-carrinho-1.png', s + 'feed-fonte-1.png', s + 'feed-brinquedos-1.png', s + 'feed-tapete-1.png', s + 'feed-cama-1.png', s + 'carrossel-filhote-1.png', s + 'carrossel-caro-shopee-1.png', 'semana-2026-12-30-c/feed-cama-1.png', 'semana-2026-12-30-c/feed-transporte-1.png'];
  ['gemini-flash-lite-latest'].forEach(m => {
    const t0 = Date.now();
    const res = lista.map(n => { if (Date.now() - t0 > 150000) return n + ': sem tempo'; const ok = ptCapaBoa_(ptBlob_('', n), true, [m]); return n.split('/').slice(-2).join('/').replace('semana-2026-', '').replace('.png', '') + ': ' + (ok ? 'OK' : 'FORA') + ' [' + PT_MOTIVO + ']'; });
    ptLog_(m + ' (' + Math.round((Date.now() - t0) / 1000) + 's) ' + res.join(' | '));
  });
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
