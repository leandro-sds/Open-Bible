# -*- coding: utf-8 -*-
# Devocional RMA no Open Bible: cópia do nucleo.py do complemento
# "Devocional RMA" para o NVDA (versão 1.1.0), sem mudanças na lógica.
# Ao atualizar o complemento, basta copiar o nucleo.py novo para cá.
# Autor: Leandro Souza


import datetime
import html
import json
import os
import re
import urllib.error
import urllib.request
from html.parser import HTMLParser

VERSAO = "1.1.0"
URL_API = "https://www.maioramor.com.br/wp-json/ls-devocional/v1/hoje"
URL_PAGINA = "https://www.maioramor.com.br/devocional-do-dia/"
AGENTE = "DevocionalRMA-NVDA/" + VERSAO
TEMPO_LIMITE = 20
# Passou mais que isto do horário marcado: o computador estava desligado ou dormindo.
TOLERANCIA_ATRASO = datetime.timedelta(minutes=5)


class ErroDevocional(Exception):
	"""Falha ao obter o devocional (internet, site fora do ar, formato inesperado)."""


class SemDevocional(ErroDevocional):
	"""O site respondeu, mas não há devocional para hoje."""


# ---------------------------------------------------------------- download

def baixar(url, tempo=TEMPO_LIMITE):
	"""Devolve (código HTTP, bytes). Erros HTTP também devolvem o corpo."""
	pedido = urllib.request.Request(
		url,
		headers={
			"User-Agent": AGENTE,
			"Accept": "application/json, text/html;q=0.9",
			"Cache-Control": "no-cache",
		},
	)
	try:
		with urllib.request.urlopen(pedido, timeout=tempo) as resp:
			return resp.status, resp.read()
	except urllib.error.HTTPError as e:
		try:
			corpo = e.read()
		except Exception:
			corpo = b""
		return e.code, corpo
	except Exception as e:
		raise ErroDevocional("Sem conexão com o site da Rádio Maior Amor (%s)." % e)


def obter_devocional(baixador=baixar, contar=False):
	"""Busca o devocional de hoje: primeiro pela rota do plugin, depois pela página.

	contar=True pede ao site para somar uma leitura pelo NVDA (uma vez por dia por computador).
	"""
	try:
		codigo, corpo = baixador(URL_API + ("?contar=1" if contar else ""))
	except ErroDevocional:
		codigo, corpo = 0, b""
	dados = None
	if corpo:
		try:
			dados = json.loads(corpo.decode("utf-8"))
		except Exception:
			dados = None
	if codigo == 200 and isinstance(dados, dict):
		dev = interpretar_json(dados)
		dev["fonte"] = "api"
		return dev
	if isinstance(dados, dict) and dados.get("code") == "ls_dd_sem_devocional":
		raise SemDevocional("Não há devocional cadastrado para hoje.")
	# Rota ainda não existe (plugin antigo) ou falhou: lê o bloco do plugin na página.
	codigo, corpo = baixador(URL_PAGINA)
	if codigo != 200:
		raise ErroDevocional("O site respondeu com o código %s." % codigo)
	return interpretar_pagina(corpo.decode("utf-8", "replace"))


# ---------------------------------------------------------------- limpeza do HTML

PERMITIDAS = {"h2", "h3", "h4", "h5", "h6", "p", "strong", "b", "em", "i",
	"ul", "ol", "li", "br", "blockquote", "cite"}
DESCARTAR_CONTEUDO = {"script", "style", "iframe", "noscript", "svg", "form", "button"}


class _Limpador(HTMLParser):
	"""Mantém só marcação de texto simples, sem atributos."""

	def __init__(self):
		super().__init__(convert_charrefs=True)
		self.saida = []
		self.ignorando = 0

	def handle_starttag(self, tag, attrs):
		if tag in DESCARTAR_CONTEUDO:
			self.ignorando += 1
		elif not self.ignorando and tag in PERMITIDAS:
			self.saida.append("<%s>" % tag)

	def handle_startendtag(self, tag, attrs):
		if not self.ignorando and tag == "br":
			self.saida.append("<br>")

	def handle_endtag(self, tag):
		if tag in DESCARTAR_CONTEUDO:
			self.ignorando = max(0, self.ignorando - 1)
		elif not self.ignorando and tag in PERMITIDAS and tag != "br":
			self.saida.append("</%s>" % tag)

	def handle_data(self, dados):
		if not self.ignorando:
			self.saida.append(html.escape(dados, quote=False))


def limpar_html(trecho):
	limp = _Limpador()
	limp.feed(trecho or "")
	limp.close()
	texto = "".join(limp.saida)
	texto = re.sub(r"<p>\s*</p>", "", texto)
	return re.sub(r"\n{2,}", "\n", texto).strip()


def texto_puro(trecho):
	return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", trecho or ""))).strip()


# ---------------------------------------------------------------- interpretação

def interpretar_json(d):
	versiculo = d.get("versiculo") or {}
	dev = {
		"data": str(d.get("data") or ""),
		"data_extenso": str(d.get("data_extenso") or ""),
		"titulo": str(d.get("titulo") or ""),
		"versiculo": str(versiculo.get("texto") or ""),
		"referencia": str(versiculo.get("referencia") or ""),
		"conteudo": limpar_html(str(d.get("conteudo") or "")),
	}
	if not dev["titulo"] and not dev["conteudo"]:
		raise ErroDevocional("O site devolveu um devocional vazio.")
	return dev


def _primeiro(padrao, texto):
	m = re.search(padrao, texto, re.S | re.I)
	return m.group(1) if m else ""


def interpretar_pagina(pagina):
	m = re.search(r'<article[^>]*class="[^"]*\bls-devocional\b[^"]*"[^>]*>(.*?)</article>', pagina, re.S | re.I)
	if not m:
		if "ls-devocional-vazio" in pagina:
			raise SemDevocional("Não há devocional cadastrado para hoje.")
		raise ErroDevocional("Não encontrei o devocional na página.")
	bloco = m.group(1)
	citacao = _primeiro(r'<blockquote[^>]*ls-devocional-versiculo[^>]*>(.*?)</blockquote>', bloco)
	conteudo = _primeiro(r'<div[^>]*ls-devocional-texto[^>]*>(.*)</div>\s*$', bloco)
	dev = {
		"data": _primeiro(r'<time[^>]*datetime="([^"]+)"', bloco),
		"data_extenso": texto_puro(_primeiro(r'<time[^>]*>(.*?)</time>', bloco)),
		"titulo": texto_puro(_primeiro(r'<h2[^>]*ls-devocional-titulo[^>]*>(.*?)</h2>', bloco)),
		"versiculo": texto_puro(_primeiro(r'<p[^>]*>(.*?)</p>', citacao)),
		"referencia": texto_puro(_primeiro(r'<cite[^>]*>(.*?)</cite>', citacao)),
		"conteudo": limpar_html(conteudo),
	}
	if not dev["titulo"] and not dev["conteudo"]:
		raise ErroDevocional("O devocional da página veio vazio.")
	return dev


BLOCOS = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "blockquote", "br", "ul", "ol"}
TITULOS = {"h1", "h2", "h3", "h4", "h5", "h6"}


class _Linhas(HTMLParser):
	"""Transforma o HTML já limpo em linhas: um parágrafo ou título por linha."""

	def __init__(self):
		super().__init__(convert_charrefs=True)
		self.linhas = []
		self.atual = []
		self.titulo = False
		self.item = False

	def _fechar(self):
		texto = re.sub(r"\s+", " ", "".join(self.atual)).strip()
		self.atual = []
		if not texto:
			return
		if self.titulo:
			# Linha em branco antes de cada título, para separar as partes.
			if self.linhas and self.linhas[-1] != "":
				self.linhas.append("")
		elif self.item:
			texto = "- " + texto
		self.linhas.append(texto)

	def handle_starttag(self, tag, attrs):
		if tag in BLOCOS:
			self._fechar()
			self.titulo = tag in TITULOS
			self.item = tag == "li"

	def handle_endtag(self, tag):
		if tag in BLOCOS:
			self._fechar()
			self.titulo = False
			self.item = False

	def handle_data(self, dados):
		self.atual.append(dados)

	def close(self):
		super().close()
		self._fechar()


def conteudo_em_linhas(conteudo_html):
	leitor = _Linhas()
	leitor.feed(conteudo_html or "")
	leitor.close()
	return leitor.linhas


def montar_texto(dev):
	"""Texto da janela do addon: cada parágrafo numa linha só, partes separadas por linha em branco."""
	linhas = [dev.get("titulo") or "Devocional do dia"]
	if dev.get("data_extenso"):
		linhas.append(dev["data_extenso"])
	if dev.get("versiculo"):
		versiculo = re.sub(r"\s+", " ", dev["versiculo"]).strip()
		if dev.get("referencia"):
			versiculo += " (%s)" % dev["referencia"]
		linhas += ["", versiculo]
	corpo = conteudo_em_linhas(dev.get("conteudo"))
	if corpo:
		if corpo[0] != "":
			linhas.append("")
		linhas += corpo
	linhas += ["", "Rádio Maior Amor - maioramor.com.br"]
	return "\n".join(linhas)


# ---------------------------------------------------------------- horário

ESPERAR, MOSTRAR, PULAR = "esperar", "mostrar", "pular"


def decidir(agora, hora, minuto, ultima_auto, ativo, mostrar_atrasado):
	"""Decide o que fazer neste momento.

	ultima_auto: data (AAAA-MM-DD) em que a exibição automática já foi resolvida.
	Devolve ESPERAR (nada a fazer), MOSTRAR ou PULAR (marcar o dia como resolvido sem mostrar).
	"""
	if not ativo:
		return ESPERAR
	hoje = agora.date().isoformat()
	if ultima_auto == hoje:
		return ESPERAR
	alvo = datetime.datetime.combine(agora.date(), datetime.time(hora, minuto))
	if agora < alvo:
		return ESPERAR
	if agora - alvo > TOLERANCIA_ATRASO and not mostrar_atrasado:
		return PULAR
	return MOSTRAR


# ---------------------------------------------------------------- estado em disco

class Estado:
	"""Guarda a última exibição automática e o devocional do dia (para abrir sem internet)."""

	def __init__(self, caminho):
		self.caminho = caminho
		self.ultima_auto = ""
		self.ultima_contagem = ""
		self.cache = None
		self.carregar()

	def carregar(self):
		try:
			with open(self.caminho, "r", encoding="utf-8") as f:
				d = json.load(f)
			self.ultima_auto = str(d.get("ultima_auto") or "")
			self.ultima_contagem = str(d.get("ultima_contagem") or "")
			cache = d.get("cache")
			self.cache = cache if isinstance(cache, dict) else None
		except Exception:
			pass

	def salvar(self):
		temp = self.caminho + ".tmp"
		try:
			with open(temp, "w", encoding="utf-8") as f:
				json.dump({"ultima_auto": self.ultima_auto, "ultima_contagem": self.ultima_contagem, "cache": self.cache}, f, ensure_ascii=False)
			os.replace(temp, self.caminho)
		except Exception:
			pass

	def cache_de_hoje(self, hoje):
		"""Devolve o devocional guardado se ele for do dia de hoje."""
		if self.cache and self.cache.get("baixado_em") == hoje:
			return self.cache.get("devocional")
		return None

	def guardar(self, dev, hoje):
		self.cache = {"baixado_em": hoje, "devocional": dev}
		self.salvar()
