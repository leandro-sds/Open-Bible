import wx
import wx.adv
import ctypes
import globalPluginHandler
import addonHandler
import json
import os
import re
import shutil
import unicodedata
import webbrowser
import random
import speech
import zipfile
import datetime
import threading
from collections import defaultdict
from scriptHandler import script

try:
	import ui
except Exception:
	ui = None

try:
	import gui
except Exception:
	gui = None

try:
	import config as nvdaConfig
except Exception:
	nvdaConfig = None

try:
	import win32clipboard
	import win32con
except Exception:
	win32clipboard = None
	win32con = None

addonHandler.initTranslation()
_ = addonHandler.gettext

def get_nvda_user_config_dir():
	if nvdaConfig and hasattr(nvdaConfig, "getUserDefaultConfigPath"):
		try:
			return nvdaConfig.getUserDefaultConfigPath()
		except Exception:
			pass

	try:
		import globalVars
		if hasattr(globalVars, "appArgs") and hasattr(globalVars.appArgs, "configPath"):
			return globalVars.appArgs.configPath
	except Exception:
		pass

	appdata = os.environ.get("APPDATA")
	if appdata:
		return os.path.join(appdata, "nvda")
	return os.path.expanduser("~")

PLUGIN_BASE_DIR = os.path.dirname(__file__)
NVDA_CONFIG_BASE = os.path.join(get_nvda_user_config_dir(), "openBible")

def _ensure_dir(path):
	try:
		absPath = os.path.abspath(path)
		parent = os.path.dirname(absPath)
		if not os.path.isdir(parent):
			return False
		os.makedirs(absPath, exist_ok=True)
		return True
	except Exception:
		return False

def _ensure_addon_config_dir():
	return _ensure_dir(NVDA_CONFIG_BASE)


_trava_gravacao = threading.Lock()


def salvar_json_seguro(caminho, dados):
	"""Grava um .json sem risco de perder o arquivo inteiro: grava primeiro
	num arquivo temporário ao lado e só troca pelo definitivo quando a
	gravação terminou inteira. Se o computador desligar no meio, fica o
	arquivo antigo ou o novo, nunca um pedaço (favoritos, notas e
	configurações não se perdem mais)."""
	temporario = caminho + ".tmp"
	with _trava_gravacao:
		with open(temporario, "w", encoding="utf-8") as f:
			json.dump(dados, f, ensure_ascii=False, indent=2)
			f.flush()
			try:
				os.fsync(f.fileno())
			except Exception:
				pass
		os.replace(temporario, caminho)


# Página para quem quiser apoiar o desenvolvimento. Aparece só no menu
# Ajuda e no Sobre, nunca como aviso que interrompe a leitura.
URL_COLABORE = "https://leandross.com.br/colabore/"


def _carregar_devocional_rma():
	"""Carrega o núcleo do devocional (openBibleLib/devocional_rma.py) pelo
	caminho do arquivo. Ele fica numa pasta à parte para o NVDA não tentar
	carregá-lo como se fosse outro complemento, e com nome próprio para não
	se misturar com o complemento Devocional RMA, se ele também estiver
	instalado."""
	import importlib.util
	caminho = os.path.join(PLUGIN_BASE_DIR, "openBibleLib", "devocional_rma.py")
	spec = importlib.util.spec_from_file_location("openBible_devocional_rma", caminho)
	modulo = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(modulo)
	return modulo


try:
	devocional_rma = _carregar_devocional_rma()
except Exception:
	devocional_rma = None

class ConfigManager:
	def __init__(self):
		_ensure_addon_config_dir()
		self.configPath = os.path.join(NVDA_CONFIG_BASE, "config.json")
		self.data = self._load()

	def _load(self):
		try:
			if os.path.exists(self.configPath):
				with open(self.configPath, "r", encoding="utf-8") as f:
					return json.load(f)
			data = {}
			self._save_direct(data)
			return data
		except Exception:
			return {}

	def _save(self):
		self._save_direct(self.data)

	def _save_direct(self, data):
		try:
			salvar_json_seguro(self.configPath, data)
		except Exception:
			if ui:
				ui.message("Open Bible: Não foi possível salvar a configuração.")

	def get_version(self):
		return self.data.get("versao")

	def set_version(self, versao):
		self.data["versao"] = versao
		self._save()

	def get_tema_escuro(self):
		return bool(self.data.get("temaEscuro", False))

	def set_tema_escuro(self, escuro):
		self.data["temaEscuro"] = bool(escuro)
		self._save()

	def get_last_position(self, versao):
		posicoes = self.data.get("ultimaPosicao", {})
		pos = posicoes.get(versao)
		if isinstance(pos, dict) and {"livro", "capitulo"} <= set(pos.keys()):
			return pos["livro"], pos["capitulo"]
		return None, None

	def set_last_position(self, versao, livro, capitulo):
		if "ultimaPosicao" not in self.data or not isinstance(self.data.get("ultimaPosicao"), dict):
			self.data["ultimaPosicao"] = {}
		self.data["ultimaPosicao"][versao] = {"livro": livro, "capitulo": capitulo}
		self._save()

	def get_skip_continue_prompt(self):
		# Padrão True = NÃO pergunta ao abrir (item do menu vem desmarcado).
		return bool(self.data.get("naoMostrarContinuar", True))

	def set_skip_continue_prompt(self, flag: bool):
		self.data["naoMostrarContinuar"] = bool(flag)
		self._save()

	def get_skip_exit_prompt(self):
		# Padrão False = PERGUNTA ao fechar (item do menu vem marcado).
		return bool(self.data.get("naoPerguntarFechar", False))

	def set_skip_exit_prompt(self, flag: bool):
		self.data["naoPerguntarFechar"] = bool(flag)
		self._save()

	def get_mostrar_numeros_versiculos(self):
		# Ligado por padrão: mantém a leitura como sempre foi.
		return bool(self.data.get("mostrarNumerosVersiculos", True))

	def set_mostrar_numeros_versiculos(self, flag):
		self.data["mostrarNumerosVersiculos"] = bool(flag)
		self._save()

	def get_mostrar_devocional(self):
		# Padrão True: o devocional do dia aparece na primeira vez que o
		# Open Bible é aberto em cada dia (item do menu vem marcado).
		return bool(self.data.get("mostrarDevocionalAoIniciar", True))

	def set_mostrar_devocional(self, flag: bool):
		self.data["mostrarDevocionalAoIniciar"] = bool(flag)
		self._save()

	def get_speak_on_startup(self):
		return bool(self.data.get("falarFavoritoAoIniciar", False))

	def set_speak_on_startup(self, flag: bool):
		self.data["falarFavoritoAoIniciar"] = bool(flag)
		self._save()

class FavoritesManager:
	def __init__(self):
		_ensure_addon_config_dir()
		self.path = os.path.join(NVDA_CONFIG_BASE, "favoritos.json")
		self.favoritos = self._load()

	def _load(self):
		try:
			if os.path.exists(self.path):
				with open(self.path, "r", encoding="utf-8") as f:
					data = json.load(f)
				data = [
					f for f in data
					if isinstance(f, dict)
					and {"livro", "capitulo", "versiculo", "texto"} <= set(f.keys())
				]
				return data
			salvar_json_seguro(self.path, [])
			return []
		except Exception:
			return []

	def all(self):
		return list(self.favoritos)

	def add_many(self, items):
		existing = {(f["livro"], f["capitulo"], f["versiculo"], f["texto"]) for f in self.favoritos}
		new_unique = []
		for it in items:
			key = (it["livro"], it["capitulo"], it["versiculo"], it["texto"])
			if key not in existing:
				new_unique.append(it)
		if new_unique:
			self.favoritos = new_unique + self.favoritos
			self._save()

	def remove_at_index(self, idx):
		if 0 <= idx < len(self.favoritos):
			del self.favoritos[idx]
			self._save()

	def _save(self):
		try:
			salvar_json_seguro(self.path, self.favoritos)
		except Exception as e:
			if ui:
				ui.message(f"Erro ao salvar favoritos: {e}")

class ReadChaptersManager:
	def __init__(self):
		_ensure_addon_config_dir()
		self.path = os.path.join(NVDA_CONFIG_BASE, "capitulos_lidos.json")
		self.lidos = self._load()
		self._lidos_set = self._build_set()

	def _build_set(self):
		return {(item["livro"], item["capitulo"]) for item in self.lidos}

	def _load(self):
		try:
			if os.path.exists(self.path):
				with open(self.path, "r", encoding="utf-8") as f:
					data = json.load(f)
				data = [
					item for item in data
					if isinstance(item, dict) and {"livro", "capitulo"} <= set(item.keys())
				]
				return data
			salvar_json_seguro(self.path, [])
			return []
		except Exception:
			return []

	def is_read(self, livro, capitulo):
		return (livro, capitulo) in self._lidos_set

	def mark_read(self, livro, capitulo):
		self.remove(livro, capitulo)
		self.lidos.insert(0, {"livro": livro, "capitulo": capitulo})
		self._lidos_set.add((livro, capitulo))
		self._save()

	def remove(self, livro, capitulo):
		self.lidos = [
			item for item in self.lidos
			if not (item["livro"] == livro and item["capitulo"] == capitulo)
		]
		self._lidos_set.discard((livro, capitulo))
		self._save()

	def remove_many(self, pares):
		"""Remove vários capítulos de uma vez, com um só
		salvamento — usado só pela restauração do plano, para
		desmarcar os capítulos do plano em capitulos_lidos.json."""
		pares = set(pares)
		if not pares:
			return
		self.lidos = [
			item for item in self.lidos
			if (item["livro"], item["capitulo"]) not in pares
		]
		self._lidos_set -= pares
		self._save()

	def all(self):
		return list(self.lidos)

	def _save(self):
		try:
			salvar_json_seguro(self.path, self.lidos)
		except Exception:
			pass

_MESES_PT = ("janeiro", "fevereiro", "março", "abril", "maio", "junho",
	"julho", "agosto", "setembro", "outubro", "novembro", "dezembro")


def _validar_horario_lembrete(texto):
	"""Valida um horário de lembrete no formato HH:MM (00:00–23:59).
	Devolve o horário normalizado ("08:00") ou "" quando vazio
	(lembrete desligado). Devolve None quando o texto é inválido.
	A hora com um dígito ("8:00") é aceita e normalizada para dois."""
	if texto is None:
		return ""
	texto = str(texto).strip()
	if not texto:
		return ""
	m = re.match(r"^(\d{1,2}):(\d{2})$", texto)
	if not m:
		return None
	try:
		hora = int(m.group(1))
		minuto = int(m.group(2))
	except Exception:
		return None
	if not (0 <= hora <= 23 and 0 <= minuto <= 59):
		return None
	return f"{hora:02d}:{minuto:02d}"


class _NomeAcessivelControle(wx.Accessible):
	"""Nome acessível fixo para um controle.

	O NVDA lê o nome do controle interno da caixa de rolagem, e o
	SetName sozinho não chegou lá: a caixa da hora era anunciada sem
	rótulo e a do minuto com o rótulo errado ("hora"). Por isso o
	nome é definido também por aqui, além do rótulo escrito antes
	do controle."""
	def __init__(self, nome):
		wx.Accessible.__init__(self)
		self._nome = nome

	def GetName(self, childId):
		if childId == 0:
			return (wx.ACC_OK, self._nome)
		return (wx.ACC_NOT_IMPLEMENTED, "")


def _definir_nome_acessivel(controle, nome):
	"""Define o nome que o NVDA anuncia para um controle: no próprio
	controle (SetName), num objeto acessível próprio e, quando a
	caixa de rolagem tem um campo de edição interno, nele também.
	Devolve o objeto acessível (guarde a referência enquanto o
	diálogo estiver aberto). Se algo falhar, não faz nada — o
	diálogo não pode quebrar por causa do nome."""
	acessivel = None
	try:
		controle.SetName(nome)
	except Exception:
		pass
	try:
		acessivel = _NomeAcessivelControle(nome)
		controle.SetAccessible(acessivel)
	except Exception:
		acessivel = None
	try:
		for filho in controle.GetChildren():
			try:
				if isinstance(filho, wx.TextCtrl):
					filho.SetName(nome)
			except Exception:
				pass
	except Exception:
		pass
	return acessivel


def _ligar_saltos_caixa_rolagem(spin, minimo, maximo):
	"""PageUp/PageDown saltam de 10 em 10 numa caixa de rolagem, sem
	passar do limite; Home vai ao mínimo e End ao máximo. As setas
	continuam mudando de 1 em 1, como antes. A tecla é ligada na
	caixa e no campo de edição interno dela, quando houver."""
	def _aoTecla(event):
		tecla = event.GetKeyCode()
		valor = spin.GetValue()
		if tecla == wx.WXK_PAGEUP:
			spin.SetValue(min(maximo, valor + 10))
		elif tecla == wx.WXK_PAGEDOWN:
			spin.SetValue(max(minimo, valor - 10))
		elif tecla == wx.WXK_HOME:
			spin.SetValue(minimo)
		elif tecla == wx.WXK_END:
			spin.SetValue(maximo)
		else:
			event.Skip()

	spin.Bind(wx.EVT_KEY_DOWN, _aoTecla)
	try:
		for filho in spin.GetChildren():
			try:
				filho.Bind(wx.EVT_KEY_DOWN, _aoTecla)
			except Exception:
				pass
	except Exception:
		pass


def _lembretes_devidos(lembrete1, ativo1, lembrete2, ativo2, agora_hhmm, hoje_iso, notificado, dia_concluido, ignorar_notificado=False):
	"""Decide quais lembretes disparam agora (função pura, sem wx nem
	arquivos, para poder testar sem o NVDA). Um lembrete só dispara
	quando: a caixa dele está marcada, tem um horário válido, o dia
	atual do plano não está concluído, o horário de hoje já passou
	(horário <= agora) e esse horário ainda não foi notificado hoje.
	Com ignorar_notificado=True, o registro de já avisado hoje é
	ignorado: usado só na verificação única da carga do NVDA, para
	avisar na abertura mesmo que o horário já tenha tocado hoje.
	Devolve a lista de horários que devem disparar, na ordem 1 e 2."""
	if dia_concluido:
		return []
	notif = notificado if isinstance(notificado, dict) else {}
	if ignorar_notificado:
		ja = set()
	elif notif.get("data") == hoje_iso:
		ja = set(notif.get("horarios") or [])
	else:
		ja = set()
	devidos = []
	for horario, ativo in ((lembrete1, ativo1), (lembrete2, ativo2)):
		if not ativo or not horario:
			continue
		if horario <= agora_hhmm and horario not in ja:
			devidos.append(horario)
	return devidos


def _hhmm_para_minutos(horario):
	"""\"HH:MM\" -> minutos desde a meia-noite; None quando inválido."""
	try:
		hora, minuto = str(horario).split(":")
		hora = int(hora)
		minuto = int(minuto)
	except Exception:
		return None
	if not (0 <= hora <= 23 and 0 <= minuto <= 59):
		return None
	return hora * 60 + minuto


def _repeticao_devida(repetir_30, repetir_60, agora_hhmm, hoje_iso, ultimo_aviso, algum_horario_passou, dia_concluido):
	"""Decide se o aviso do plano deve repetir agora (função pura,
	para poder testar sem o NVDA). Devolve o intervalo em minutos
	(30 ou 60) ou 0 quando não deve repetir. Repete só quando: o
	dia atual não está concluído, algum horário de lembrete já
	passou hoje e já houve um aviso hoje (na hora marcada ou na
	carga do NVDA) há pelo menos um intervalo. A primeira
	repetição vem um intervalo depois do último aviso do dia —
	assim o leitor é avisado de novo mesmo sem reiniciar o NVDA.
	Se as duas repetições estiverem marcadas, vale a de 30."""
	if dia_concluido or not algum_horario_passou:
		return 0
	intervalo = 30 if repetir_30 else (60 if repetir_60 else 0)
	if not intervalo:
		return 0
	ultimo = ultimo_aviso if isinstance(ultimo_aviso, dict) else {}
	if ultimo.get("data") != hoje_iso:
		return 0
	agora = _hhmm_para_minutos(agora_hhmm)
	ultimo_min = _hhmm_para_minutos(ultimo.get("hora", ""))
	if agora is None or ultimo_min is None:
		return 0
	if agora - ultimo_min >= intervalo:
		return intervalo
	return 0


class PlanManager:
	"""Plano de leitura da Bíblia em 1 ano (365 dias).

	O plano em si (lista de referências) vem de plano_leitura.json, que
	acompanha o complemento. O progresso (dia atual e se o plano já foi
	iniciado) fica em plano_progresso.json, na pasta de dados do NVDA,
	como os outros dados do usuário — e entra no backup junto com eles.

	Um dia só está concluído quando TODOS os capítulos dele já foram
	lidos (capitulos_lidos.json, via ReadChaptersManager). Não há botão
	para marcar o dia à mão. Um capítulo do plano só conta como lido
	quando o leitor termina ele — apertando "Próximo" para avançar
	para o próximo capítulo do dia, ou confirmando no diálogo de
	conclusão do dia. Só abrir o capítulo para olhar não marca nada."""
	def __init__(self, readManager):
		self.readManager = readManager
		self.path = os.path.join(PLUGIN_BASE_DIR, "plano_leitura.json")
		self.progressPath = os.path.join(NVDA_CONFIG_BASE, "plano_progresso.json")
		self.dias = {}
		self._capitulo_para_dia = {}
		self._carregar_plano()
		self._progresso = self._carregar_progresso()
		# Migração: o dia em que o plano começou (dia_inicial) só
		# passou a ser guardado depois. Quem já usava o plano antes
		# disso começou no maior entre o dia guardado e o dia
		# seguinte ao último dia concluído — assim um número
		# guardado antigo (de quando só olhar outro dia mudava o
		# dia atual) não vira centenas de dias perdidos sem
		# sentido. A data de início (data_inicio) é guardada
		# junto, no bloco abaixo.
		if self._progresso.get("iniciado") and "dia_inicial" not in self._progresso:
			try:
				ultimo = 0
				for n in range(365, 0, -1):
					if self.dia_concluido(n):
						ultimo = n
						break
				self._progresso["dia_inicial"] = min(max(self.get_dia_atual(), ultimo + 1), 365)
			except Exception:
				self._progresso["dia_inicial"] = self.get_dia_atual()
			self._salvar_progresso()
		# Migração da data de início: a data só passou a ser
		# guardada depois. Quem já usava o plano antes disso
		# começou no dia_inicial na data que ele tem no modelo
		# antigo do calendário (1 de janeiro de 2026 + dia_inicial
		# − 1) — assim as datas de quem já começou não mudam: o
		# dia 1 continua sendo 1 de janeiro de 2026 e o dia 365,
		# 31 de dezembro de 2026.
		if self._progresso.get("iniciado") and "data_inicio" not in self._progresso:
			try:
				inicio = self.get_dia_inicial()
				self._progresso["data_inicio"] = (datetime.date(2026, 1, 1) + datetime.timedelta(days=inicio - 1)).isoformat()
			except Exception:
				pass
			self._salvar_progresso()

	def _carregar_plano(self):
		try:
			with open(self.path, "r", encoding="utf-8") as f:
				dados = json.load(f)
			for d in dados.get("dias", []):
				n = int(d["dia"])
				leituras = [(l["livro"], int(l["capitulo"])) for l in d.get("leituras", [])]
				self.dias[n] = leituras
				for sigla, cap in leituras:
					self._capitulo_para_dia[(sigla, cap)] = n
		except Exception:
			self.dias = {}
			self._capitulo_para_dia = {}

	def _carregar_progresso(self):
		try:
			if os.path.exists(self.progressPath):
				with open(self.progressPath, "r", encoding="utf-8") as f:
					dados = json.load(f)
				if isinstance(dados, dict):
					return dados
		except Exception:
			pass
		return {"dia_atual": 1, "iniciado": False}

	def _salvar_progresso(self):
		try:
			_ensure_addon_config_dir()
			salvar_json_seguro(self.progressPath, self._progresso)
		except Exception:
			pass

	def recarregar_progresso(self):
		"""Relê plano_progresso.json do disco. O progresso em memória
		pode ficar desatualizado quando outra parte do complemento
		(o temporizador do lembrete) grava no arquivo — sem isso,
		um salvamento depois apagaria o registro do lembrete já
		avisado hoje e ele tocaria de novo."""
		try:
			dados = self._carregar_progresso()
			if isinstance(dados, dict):
				self._progresso = dados
		except Exception:
			pass

	def get_lembretes(self):
		"""Lembretes do plano: (horario1, ativo1, horario2, ativo2).
		Horário vazio ou caixa desmarcada = lembrete desligado."""
		l1 = _validar_horario_lembrete(self._progresso.get("lembrete1", "")) or ""
		l2 = _validar_horario_lembrete(self._progresso.get("lembrete2", "")) or ""
		return (l1, bool(self._progresso.get("lembrete1_ativo", False)),
			l2, bool(self._progresso.get("lembrete2_ativo", False)))

	def set_lembretes(self, horario1, ativo1, horario2, ativo2):
		"""Guarda os horários e as caixas dos lembretes em
		plano_progresso.json (chaves lembrete1, lembrete1_ativo,
		lembrete2, lembrete2_ativo). Horário inválido levanta
		ValueError — o diálogo valida antes e mostra o erro."""
		h1 = _validar_horario_lembrete(horario1)
		h2 = _validar_horario_lembrete(horario2)
		if h1 is None or h2 is None:
			raise ValueError("Horário inválido. Use o formato HH:MM, por exemplo 08:00.")
		self._progresso["lembrete1"] = h1
		self._progresso["lembrete1_ativo"] = bool(ativo1)
		self._progresso["lembrete2"] = h2
		self._progresso["lembrete2_ativo"] = bool(ativo2)
		self._salvar_progresso()

	def lembrete_notificado_hoje(self):
		"""Registro de quais horários já foram notificados hoje:
		{"data": "2026-12-26", "horarios": ["08:00"]}."""
		notif = self._progresso.get("lembrete_notificado")
		if isinstance(notif, dict):
			return notif
		return {"data": "", "horarios": []}

	def registrar_lembrete_notificado(self, horario):
		"""Marca um horário como já notificado hoje, para não
		repetir no mesmo dia. Se o registro é de outro dia,
		começa de novo."""
		hoje = datetime.date.today().isoformat()
		notif = self.lembrete_notificado_hoje()
		if notif.get("data") != hoje:
			notif = {"data": hoje, "horarios": []}
		horarios = list(notif.get("horarios") or [])
		if horario not in horarios:
			horarios.append(horario)
		notif["horarios"] = horarios
		self._progresso["lembrete_notificado"] = notif
		self._salvar_progresso()

	def get_repeticao(self):
		"""Repetição do aviso: (repetir a cada 30 min, repetir a
		cada 60 min). Só uma das duas fica marcada."""
		return (bool(self._progresso.get("repetir_30", False)),
			bool(self._progresso.get("repetir_60", False)))

	def set_repeticao(self, repetir_30, repetir_60):
		"""Guarda a repetição do aviso em plano_progresso.json
		(chaves repetir_30, repetir_60). Só uma pode estar
		marcada: se as duas vierem marcadas, vale a de 30."""
		r30 = bool(repetir_30)
		r60 = bool(repetir_60) and not r30
		self._progresso["repetir_30"] = r30
		self._progresso["repetir_60"] = r60
		self._salvar_progresso()

	def ultimo_aviso_lembrete(self):
		"""Último aviso do lembrete: {"data": "2026-12-26",
		"hora": "08:00"} — de hoje, para a repetição saber
		quando avisar de novo."""
		ultimo = self._progresso.get("lembrete_ultimo_aviso")
		if isinstance(ultimo, dict):
			return ultimo
		return {"data": "", "hora": ""}

	def registrar_ultimo_aviso_lembrete(self, hora_hhmm):
		"""Guarda a hora do último aviso do lembrete de hoje,
		para a repetição avisar de novo um intervalo depois."""
		hoje = datetime.date.today().isoformat()
		self._progresso["lembrete_ultimo_aviso"] = {"data": hoje, "hora": hora_hhmm}
		self._salvar_progresso()

	def total_dias(self):
		return len(self.dias)

	def dia(self, n):
		return list(self.dias.get(n, []))

	def dia_do_capitulo(self, livro, capitulo):
		return self._capitulo_para_dia.get((livro, capitulo))

	def dia_concluido(self, n):
		leituras = self.dias.get(n, [])
		if not leituras:
			return False
		return all(self.readManager.is_read(livro, cap) for livro, cap in leituras)

	def foi_iniciado(self):
		return bool(self._progresso.get("iniciado"))

	def get_dia_atual(self):
		try:
			n = int(self._progresso.get("dia_atual", 1))
		except Exception:
			n = 1
		if self.dias:
			return min(max(n, 1), 365)
		return 1

	def dia_efetivo_atual(self):
		"""Dia que o leitor deve ler agora: o dia atual, se ainda
		não foi concluído; se o dia atual já foi concluído, o
		próximo dia pendente depois dele. None quando todos os
		365 dias já foram concluídos."""
		atual = self.get_dia_atual()
		if not self.dia_concluido(atual):
			return atual
		return self.proximo_pendente(atual)

	def get_dia_inicial(self):
		"""Dia em que o plano começou no complemento (1 a 365)."""
		try:
			n = int(self._progresso.get("dia_inicial", 0))
		except Exception:
			n = 0
		if 1 <= n <= 365:
			return n
		return self.get_dia_atual()

	def get_data_inicio(self):
		"""Data em que o plano começou (a data do dia_inicial):
		um datetime.date. Sem data guardada, usa a data do
		dia_inicial no modelo antigo do calendário (1 de janeiro
		de 2026 + dia_inicial − 1)."""
		try:
			texto = str(self._progresso.get("data_inicio", "")).strip()
			if texto:
				return datetime.date.fromisoformat(texto)
		except Exception:
			pass
		try:
			return datetime.date(2026, 1, 1) + datetime.timedelta(days=self.get_dia_inicial() - 1)
		except Exception:
			return datetime.date(2026, 1, 1)

	def data_do_dia(self, dia):
		"""Data do calendário de um dia do plano: data_inicio +
		(dia − dia_inicial) dias."""
		try:
			return self.get_data_inicio() + datetime.timedelta(days=int(dia) - self.get_dia_inicial())
		except Exception:
			return datetime.date(2026, 1, 1) + datetime.timedelta(days=int(dia) - 1)

	def data_do_dia_texto(self, dia):
		"""Data do dia sem o ano: "26 de dezembro"."""
		data = self.data_do_dia(dia)
		return f"{data.day} de {_MESES_PT[data.month - 1]}"

	def data_do_dia_texto_com_ano(self, dia):
		"""Data do dia com o ano: "26 de dezembro de 2026"."""
		data = self.data_do_dia(dia)
		return f"{data.day} de {_MESES_PT[data.month - 1]} de {data.year}"

	def set_dia_atual(self, n, iniciado=True):
		n = min(max(int(n), 1), 365)
		# Na primeira vez que o plano é iniciado, guarda o dia em
		# que ele começou e a data de hoje: a data de cada dia do
		# plano é calculada a partir daí (data_inicio + dia −
		# dia_inicial).
		if iniciado and not self._progresso.get("iniciado") and "dia_inicial" not in self._progresso:
			self._progresso["dia_inicial"] = n
			self._progresso["data_inicio"] = datetime.date.today().isoformat()
		self._progresso["dia_atual"] = n
		if iniciado:
			self._progresso["iniciado"] = True
		self._salvar_progresso()

	def proximo_pendente(self, apos=None):
		"""Próximo dia pendente depois de `apos` (ou do dia atual). Se
		não houver nenhum depois, volta para o primeiro pendente do
		começo — assim quem está no dia 360 e o conclui vai para o 361,
		e não volta para o dia 1."""
		inicio = (apos if apos is not None else self.get_dia_atual()) + 1
		for n in list(range(inicio, 366)) + list(range(1, inicio)):
			if n in self.dias and not self.dia_concluido(n):
				return n
		return None

	def avancar_dia_atual(self):
		"""Depois de concluir o dia atual, avança para o próximo pendente."""
		if self.dia_concluido(self.get_dia_atual()):
			prox = self.proximo_pendente(self.get_dia_atual())
			if prox is not None:
				self.set_dia_atual(prox)

	def dia_hoje_plano(self):
		"""Número do dia do plano que cai hoje: dia_inicial +
		(hoje − data_inicio) em dias. Antes da data de início,
		vale o dia_inicial — ainda não há atraso para contar."""
		try:
			hoje = datetime.date.today()
			delta = (hoje - self.get_data_inicio()).days
			if delta <= 0:
				return self.get_dia_inicial()
			return self.get_dia_inicial() + delta
		except Exception:
			return self.get_dia_atual()

	def dias_perdidos(self):
		"""Dias perdidos: os dias ANTES do dia de hoje que não
		estão concluídos no complemento — inclusive os dias
		anteriores ao começo do plano nele, quando não foram
		lidos aqui. Hoje nunca conta como perdido, porque ainda
		dá para ler. Calculado na hora, toda vez que a tela do
		dia é mostrada — nada fica guardado por causa dele."""
		if not self.dias or not self.foi_iniciado():
			return 0
		hoje = self.dia_hoje_plano()
		if hoje <= 1:
			return 0
		# Antes da data de início não há atraso nenhum para
		# contar: o dia de hoje ainda é o dia_inicial.
		try:
			if datetime.date.today() < self.get_data_inicio():
				return 0
		except Exception:
			pass
		perdidos = 0
		for n in range(1, min(hoje, 366)):
			if n in self.dias and not self.dia_concluido(n):
				perdidos += 1
		return perdidos

	def status_em_dia(self):
		"""Situação do leitor no plano: "Em dia" ou "N dia(s)
		perdido(s)". Antes de o plano ser iniciado, ou sem os
		dados do plano carregados, não há atraso nenhum para
		contar."""
		perdidos = self.dias_perdidos()
		if perdidos == 0:
			return "Em dia"
		return "1 dia perdido" if perdidos == 1 else f"{perdidos} dias perdidos"

	def restaurar_plano(self):
		"""Volta o plano para os padrões: dia atual 1, plano não
		iniciado, dia inicial e data de início apagados — na
		próxima vez a tela de boas-vindas aparece de novo. Também
		desmarca os capítulos do plano em capitulos_lidos.json
		(quem só abriu um capítulo para olhar, sem terminar, não
		fica com ele marcado) — capítulos fora do plano, lidos na
		leitura normal, são mantidos. Atenção: se o leitor leu de
		verdade um capítulo do plano fora do plano, restaurar
		também desmarca esse capítulo."""
		try:
			self.readManager.remove_many(list(self._capitulo_para_dia.keys()))
		except Exception:
			pass
		# Os lembretes não são apagados: restaurar só zera o
		# progresso. O registro de "já avisado hoje" e o do último
		# aviso são apagados junto, porque o dia 1 volta a estar
		# pendente. A repetição (30/60 minutos) também é mantida.
		lembretes = {chave: self._progresso.get(chave) for chave in
			("lembrete1", "lembrete1_ativo", "lembrete2", "lembrete2_ativo",
			 "repetir_30", "repetir_60")
			if chave in self._progresso}
		self._progresso = {"dia_atual": 1, "iniciado": False}
		self._progresso.update(lembretes)
		self._salvar_progresso()


def ocultar_pasta(caminho):
	"""Marca uma pasta como Oculta pro Windows (atributo nativo do
	sistema de arquivos) — some da visão padrão do Explorer, sem afetar
	em nada a leitura/escrita normal de arquivos ali dentro."""
	try:
		FILE_ATTRIBUTE_HIDDEN = 0x02
		ctypes.windll.kernel32.SetFileAttributesW(str(caminho), FILE_ATTRIBUTE_HIDDEN)
	except Exception:
		pass


class BibleManager:
	def __init__(self, pluginBaseDir):
		self.baseDir = pluginBaseDir
		self.bibliasDir = os.path.join(self.baseDir, "biblias")
		self.versoes = self._detectarVersoes()
		self.versaoAtual = None
		self.bible_tree = {}
		self.indexPorLivro = defaultdict(list)
		self.indexCapPorLivro = defaultdict(set)
		self._textosNormalizados = None

	def _detectarVersoes(self):
		versoes = {}
		try:
			if not os.path.isdir(self.bibliasDir):
				os.makedirs(self.bibliasDir, exist_ok=True)
			ocultar_pasta(self.bibliasDir)
			for f in sorted(os.listdir(self.bibliasDir)):
				if f.lower().endswith(".json"):
					base = f[:-5]
					nome = base.split("_", 1)[-1] if "_" in base else base
					versoes[nome] = os.path.join(self.bibliasDir, f)
		except Exception:
			pass
		return versoes

	def listar_nomes(self):
		return list(self.versoes.keys())

	def has_versions(self):
		return bool(self.versoes)

	def carregar(self, versao):
		caminho = self.versoes.get(versao)
		if not caminho:
			raise FileNotFoundError(f"Versão '{versao}' não encontrada.")
		with open(caminho, "r", encoding="utf-8") as f:
			biblia = json.load(f)

		# Monta tudo em variáveis novas e só troca no final: se a Bíblia
		# tiver algum defeito no meio, a versão que já estava aberta
		# continua inteira, em vez de ficar pela metade.
		bt = defaultdict(lambda: defaultdict(list))
		ipl = defaultdict(list)
		icpl = defaultdict(set)

		for v in biblia:
			livro = v["livro"]
			cap = v["capitulo"]
			bt[livro][cap].append(v)
			ipl[livro].append(v)
			icpl[livro].add(cap)

		if not bt:
			raise ValueError(f"A versão '{versao}' está vazia.")

		self.bible_tree = bt
		self.indexPorLivro = ipl
		self.indexCapPorLivro = icpl
		self._textosNormalizados = None  # cache da busca sem acentos
		self.versaoAtual = versao
		return biblia

	def textos_normalizados(self):
		"""Texto de cada versículo já sem acentos e em minúsculas, guardado
		depois da primeira busca. Tirar os acentos dos ~31 mil versículos
		era o que mais pesava em cada busca; agora isso é feito uma vez só
		por versão aberta, e as buscas seguintes ficam quase instantâneas."""
		cache = getattr(self, "_textosNormalizados", None)
		if cache is None:
			cache = {}
			for lista_versos in self.indexPorLivro.values():
				for v in lista_versos:
					cache[id(v)] = normalizar(v.get("texto", ""))
			self._textosNormalizados = cache
		return cache

	def carregar_para_leitura(self, versao):
		caminho = self.versoes.get(versao)
		if not caminho:
			raise FileNotFoundError(f"Versão '{versao}' não encontrada.")
		with open(caminho, "r", encoding="utf-8") as f:
			biblia = json.load(f)
		return biblia

	def adicionar_arquivo_json(self, origem):
		if not os.path.isfile(origem) or not origem.lower().endswith(".json"):
			raise ValueError("Arquivo inválido. Selecione um .json.")
		# Confere se é mesmo uma Bíblia no formato do Open Bible, e não um
		# .json qualquer. Antes, qualquer JSON válido era aceito e só dava
		# erro depois, na hora de abrir, ou deixava a lista de livros vazia.
		try:
			with open(origem, "r", encoding="utf-8-sig") as f:
				conteudo = json.load(f)
		except Exception:
			raise ValueError("O arquivo não pôde ser lido como JSON.")
		campos = {"livro", "capitulo", "versiculo", "texto"}
		if (not isinstance(conteudo, list) or not conteudo
				or not all(isinstance(v, dict) and campos <= set(v.keys()) for v in conteudo)):
			raise ValueError(
				"Este arquivo não é uma Bíblia no formato do Open Bible "
				"(cada versículo precisa ter livro, capítulo, versículo e texto).")
		del conteudo
		os.makedirs(self.bibliasDir, exist_ok=True)
		nomeArquivo = os.path.basename(origem)
		destino = os.path.join(self.bibliasDir, nomeArquivo)
		shutil.copy2(origem, destino)
		base = nomeArquivo[:-5]
		nome = base.split("_", 1)[-1] if "_" in base else base
		self.versoes[nome] = destino

	def remover_versao(self, versao):
		caminho = self.versoes.get(versao)
		if not caminho:
			raise FileNotFoundError("Versão não encontrada.")
		try:
			os.remove(caminho)
		except Exception as e:
			raise RuntimeError(f"Falha ao remover arquivo: {e}")
		self.versoes.pop(versao, None)

class NotesManager:
	def __init__(self, versao):
		_ensure_addon_config_dir()
		self.versao = versao
		self.path = os.path.join(NVDA_CONFIG_BASE, f"notas_{versao}.json")
		self.notas = self._load()

	def _load(self):
		try:
			if os.path.exists(self.path):
				with open(self.path, "r", encoding="utf-8") as f:
					data = json.load(f)
				data = [
					n for n in data
					if isinstance(n, dict) and {"livro", "capitulo", "nota"} <= set(n.keys())
				]
				return data
			salvar_json_seguro(self.path, [])
			return []
		except Exception:
			return []

	def all(self):
		return self.notas

	def add(self, nota):
		self.notas.append(nota)
		self._save()

	def remove(self, nota):
		try:
			self.notas.remove(nota)
			self._save()
		except ValueError:
			pass

	def _save(self):
		try:
			salvar_json_seguro(self.path, self.notas)
		except Exception as e:
			if ui:
				ui.message(f"Erro ao salvar notas da versão {self.versao}: {e}")

NOMES_LIVROS = {
	"Gn": "Gênesis", "Ex": "Êxodo", "Lv": "Levítico", "Nm": "Números", "Dt": "Deuteronômio",
	"Js": "Josué", "Jz": "Juízes", "Rt": "Rute", "1Sm": "1º Samuel", "2Sm": "2º Samuel",
	"1Rs": "1º Reis", "2Rs": "2º Reis", "1Cr": "1º Crônicas", "2Cr": "2º Crônicas",
	"Ed": "Esdras", "Ne": "Neemias", "Tb": "Tobias", "Jt": "Judite", "Et": "Ester",
	"1Mc": "1º Macabeus", "2Mc": "2º Macabeus",
	"Jó": "Jó", "Sl": "Salmos", "Pv": "Provérbios", "Ec": "Eclesiastes", "Ct": "Cânticos",
	"Sb": "Sabedoria", "Eclo": "Eclesiástico",
	"Is": "Isaías", "Jr": "Jeremias", "Lm": "Lamentações", "Br": "Baruc", "Ez": "Ezequiel", "Dn": "Daniel",
	"Os": "Oseias", "Jl": "Joel", "Am": "Amós", "Ob": "Obadias", "Jn": "Jonas",
	"Mq": "Miquéias", "Na": "Naum", "Hc": "Habacuque", "Sf": "Sofonias", "Ag": "Ageu",
	"Zc": "Zacarias", "Ml": "Malaquias",
	"Mt": "Mateus", "Mc": "Marcos", "Lc": "Lucas", "Jo": "João", "At": "Atos",
	"Rm": "Romanos", "1Co": "1ª Coríntios", "2Co": "2ª Coríntios", "Gl": "Gálatas", "Ef": "Efésios",
	"Fp": "Filipenses", "Cl": "Colossenses", "1Ts": "1ª Tessalonicenses", "2Ts": "2ª Tessalonicenses",
	"1Tm": "1ª Timóteo", "2Tm": "2ª Timóteo", "Tt": "Tito", "Fm": "Filemom", "Hb": "Hebreus",
	"Tg": "Tiago", "1Pe": "1ª Pedro", "2Pe": "2ª Pedro", "1Jo": "1ª João", "2Jo": "2ª João", "3Jo": "3ª João",
	"Jd": "Judas", "Ap": "Apocalipse"
}

def normalizar(txt):
	return ''.join(
		c for c in unicodedata.normalize('NFD', txt)
		if unicodedata.category(c) != 'Mn'
	).lower()

# ------------------------------------------------------------------ devocional
# O devocional do dia vem do site da Rádio Maior Amor, pelo mesmo núcleo do
# complemento "Devocional RMA" do NVDA (openBibleLib/devocional_rma.py).

def _versao_do_addon():
	try:
		return addonHandler.getCodeAddon().manifest["version"]
	except Exception:
		return ""


if devocional_rma is not None:
	devocional_rma.AGENTE = "OpenBible-NVDA/" + _versao_do_addon()

# Outras formas comuns de escrever o nome de um livro, já normalizadas
# (sem acentos, sem espaços, minúsculas).
_APELIDOS_LIVROS = {
	"salmo": "Sl", "cantares": "Ct", "cantico": "Ct", "canticodoscanticos": "Ct",
	"cantaresdesalomao": "Ct", "canticodesalomao": "Ct", "canticosdesalomao": "Ct",
	"revelacao": "Ap", "apocalipsedejoao": "Ap", "atosdosapostolos": "At",
	"miqueias": "Mq", "oseas": "Os", "abdias": "Ob", "baruque": "Br",
	"sabedoriadesalomao": "Sb", "lamentacoesdejeremias": "Lm", "eclesiastico": "Eclo",
	"sirac": "Eclo", "eclesiasticoousirac": "Eclo",
}
_ORDINAIS = {"i": "1", "ii": "2", "iii": "3", "primeiro": "1", "primeira": "1",
	"segundo": "2", "segunda": "2", "terceiro": "3", "terceira": "3"}


def _chave_livro(nome):
	"""'1ª Coríntios', 'I Coríntios', '1 Corintios' e '1Coríntios' viram
	todos '1corintios'."""
	t = unicodedata.normalize("NFD", str(nome or ""))
	t = "".join(c for c in t if unicodedata.category(c) != "Mn").lower()
	t = re.sub(r"[ºª°\.]", " ", t)
	partes = t.split()
	if partes and partes[0] in _ORDINAIS:
		partes[0] = _ORDINAIS[partes[0]]
	return "".join(partes)


def resolver_referencia_devocional(referencia, bible_tree):
	"""Transforma 'Josué 1:9' (ou 'João 3:16-18', 'Salmos 23:1,4') em
	(sigla, capítulo, [versículos]) conferindo se existem na versão aberta.
	Devolve None se não reconhecer — aí o botão "Ir para o versículo"
	simplesmente não aparece."""
	achado = re.match(r"^\s*(.+?)\s*(\d+)\s*[:\.]\s*([\d\s,\-–]+)\s*$", str(referencia or ""))
	if not achado:
		return None
	nome, cap, trecho = achado.group(1), int(achado.group(2)), achado.group(3)
	# Livro: primeiro a sigla exata, depois o nome, depois os apelidos.
	sigla = next((sg for sg in NOMES_LIVROS if sg.lower() == nome.strip().lower()), None)
	if sigla is None:
		chave = _chave_livro(nome)
		for sg, nm in NOMES_LIVROS.items():
			if _chave_livro(nm) == chave:
				sigla = sg
				break
		if sigla is None:
			sigla = _APELIDOS_LIVROS.get(chave)
	if sigla is None or sigla not in bible_tree or cap not in bible_tree[sigla]:
		return None
	existentes = {v["versiculo"] for v in bible_tree[sigla][cap]}
	versos = []
	for parte in re.split(r"\s*,\s*", trecho.strip()):
		if not parte:
			continue
		faixa = re.split(r"\s*[-–]\s*", parte)
		try:
			inicio = int(faixa[0])
			fim = int(faixa[-1]) if len(faixa) > 1 and faixa[-1] else inicio
		except ValueError:
			continue
		for n in range(inicio, min(fim, inicio + 200) + 1):
			if n in existentes and n not in versos:
				versos.append(n)
	if not versos:
		return None
	return sigla, cap, versos


class DialogoDevocional(wx.Dialog):
	"""Janela do devocional, no mesmo jeito do complemento do NVDA: texto
	somente leitura, um parágrafo por linha (cada seta lê um parágrafo
	inteiro), e os botões Ir para o versículo, Ler no site e Fechar."""

	ID_IR_VERSICULO = wx.NewIdRef()

	def __init__(self, parent, dev, alvo_versiculo):
		super().__init__(parent, title="Devocional do dia",
			style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		principal = wx.BoxSizer(wx.VERTICAL)
		principal.Add(wx.StaticText(self, label="Devocional do dia:"), 0, wx.LEFT | wx.RIGHT | wx.TOP, 10)
		self.texto = wx.TextCtrl(self, value=devocional_rma.montar_texto(dev), size=(760, 440),
			style=wx.TE_MULTILINE | wx.TE_READONLY | wx.HSCROLL | wx.TE_NOHIDESEL)
		# Igual ao complemento: o texto do devocional não vai para a área
		# de transferência.
		self.texto.Bind(wx.EVT_TEXT_COPY, lambda e: None)
		self.texto.Bind(wx.EVT_TEXT_CUT, lambda e: None)
		self.texto.Bind(wx.EVT_KEY_DOWN, self._aoTeclar)
		principal.Add(self.texto, 1, wx.EXPAND | wx.ALL, 10)
		botoes = wx.BoxSizer(wx.HORIZONTAL)
		if alvo_versiculo:
			self.botaoVersiculo = wx.Button(self, self.ID_IR_VERSICULO, label="Ir para o &versículo")
			botoes.Add(self.botaoVersiculo, 0, wx.RIGHT, 10)
			self.botaoVersiculo.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(self.ID_IR_VERSICULO))
		self.botaoSite = wx.Button(self, label="Ler no &site")
		self.botaoFechar = wx.Button(self, wx.ID_CLOSE, label="&Fechar")
		botoes.Add(self.botaoSite, 0, wx.RIGHT, 10)
		botoes.Add(self.botaoFechar, 0)
		principal.Add(botoes, 0, wx.ALIGN_RIGHT | wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)
		self.botaoSite.Bind(wx.EVT_BUTTON, self._abrirSite)
		self.botaoFechar.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CLOSE))
		self.SetEscapeId(wx.ID_CLOSE)
		self.SetSizerAndFit(principal)
		self.CentreOnParent()
		self.texto.SetInsertionPoint(0)
		self.texto.SetFocus()

	def _abrirSite(self, evt):
		try:
			webbrowser.open(devocional_rma.URL_PAGINA)
		except Exception:
			wx.MessageBox("Não foi possível abrir o navegador. O endereço é:\n\n" + devocional_rma.URL_PAGINA,
				"Devocional do dia", wx.OK | wx.ICON_INFORMATION, self)

	def _aoTeclar(self, evt):
		tecla = evt.GetKeyCode()
		copiar = evt.ControlDown() and tecla in (ord("C"), ord("X"), wx.WXK_INSERT)
		recortar = evt.ShiftDown() and tecla == wx.WXK_DELETE
		if copiar or recortar:
			return
		evt.Skip()



class ListaWrapper(wx.ListCtrl):
	def __init__(self, parent, name="Lista de seleção"):
		super().__init__(
			parent,
			style=wx.LC_REPORT | wx.LC_SINGLE_SEL | wx.LC_NO_HEADER,
			name=name
		)
		self._itens = []
		col = wx.ListItem()
		col.SetText("")
		col.SetWidth(-2)
		self.InsertColumn(0, col)
		self.Bind(wx.EVT_SIZE, self._onResize)

	def _onResize(self, event):
		try:
			w = self.GetClientSize().width
			if w > 0:
				self.SetColumnWidth(0, w)
		except Exception:
			pass
		event.Skip()

	def _syncColWidth(self):
		try:
			w = self.GetClientSize().width
			if w > 0:
				self.SetColumnWidth(0, w)
		except Exception:
			pass

	def Clear(self):
		self.DeleteAllItems()
		self._itens = []

	def GetCount(self):
		return self.GetItemCount()

	def GetString(self, idx):
		if 0 <= idx < len(self._itens):
			return self._itens[idx]
		return ""

	def SetString(self, idx, s):
		if 0 <= idx < len(self._itens):
			self._itens[idx] = s
			self.SetItemText(idx, s)

	def Append(self, s):
		idx = self.InsertItem(self.GetItemCount(), s)
		self._itens.append(s)
		return idx

	def AppendItems(self, strings):
		self.Freeze()
		try:
			for s in strings:
				self.InsertItem(self.GetItemCount(), s)
				self._itens.append(s)
			self._syncColWidth()
		finally:
			self.Thaw()

	def Delete(self, idx):
		if 0 <= idx < self.GetItemCount():
			self.DeleteItem(idx)
			if 0 <= idx < len(self._itens):
				del self._itens[idx]

	def GetSelection(self):
		idx = self.GetNextItem(-1, wx.LIST_NEXT_ALL, wx.LIST_STATE_SELECTED)
		return idx if idx != -1 else wx.NOT_FOUND

	def SetSelection(self, idx):
		current = self.GetSelection()
		if current != wx.NOT_FOUND and current != idx:
			self.SetItemState(current, 0, wx.LIST_STATE_SELECTED | wx.LIST_STATE_FOCUSED)
		if idx == wx.NOT_FOUND:
			return
		count = self.GetItemCount()
		if 0 <= idx < count:
			self.SetItemState(idx, wx.LIST_STATE_SELECTED | wx.LIST_STATE_FOCUSED, wx.LIST_STATE_SELECTED | wx.LIST_STATE_FOCUSED)

	def EnsureVisible(self, idx):
		count = self.GetItemCount()
		if 0 <= idx < count:
			super().EnsureVisible(idx)

	def SetBackgroundColour(self, colour):
		super().SetBackgroundColour(colour)

	def SetForegroundColour(self, colour):
		super().SetForegroundColour(colour)

class BibliaFrame(wx.Frame):
	def __init__(self, biblia, notas, bibleManager, notesManager, versaoAtual, configManager, favoritesManager):
		super().__init__(None, title="Open Bible", size=(1100, 750))
		self.biblia = biblia or []
		self.notas = notas or []
		self.bibleManager = bibleManager
		self.notesManager = notesManager
		self.configManager = configManager
		self.favoritesManager = favoritesManager
		self.readManager = ReadChaptersManager()
		self.planManager = PlanManager(self.readManager)
		self.versaoAtual = versaoAtual

		self.nivel = "livros"
		self.livroAtual = None
		self.capituloAtual = None
		self.capitulos = []
		self.resultadosBusca = []
		self.paginaAtual = 0
		self.itensPorPagina = 18

		self.leituraAtiva = False
		self.leituraTimer = wx.Timer(self)
		self.leituraIndice = 0
		self._leituraTotalVersos = 0
		self.Bind(wx.EVT_TIMER, self._onLeituraTick, self.leituraTimer)

		self.ultimoContextoBusca = None
		self.favoritos = self.favoritesManager.all()
		self.favPaginaAtual = 0
		self.favItensPorPagina = 10

		self.lidosLista = []
		self.lidosPaginaAtual = 0
		self.lidosItensPorPagina = 15

		self.planoDiaAtual = None
		self.planoLeituras = []
		self._leituraDoPlano = False
		try:
			self._diasConcluidosAnunciados = {n for n in range(1, 366) if self.planManager.dia_concluido(n)}
		except Exception:
			self._diasConcluidosAnunciados = set()

		self._ultimoLivroSelecionado = None
		self._ultimoCapituloSelecionado = None

		self._lastVisitedBook = None
		self._lastVisitedChapter = None
		self._precisaBoasVindas = True

		self._navigationStack = []

		self.indexNotasPorLivro = defaultdict(list)
		self._buildNotesIndex()
		self._markedIndices = set()
		self._clipboardInProgress = False
		self._primeira_exibicao = True
		self._txtUpdateTimer = wx.Timer(self)
		self.Bind(wx.EVT_TIMER, self._onTxtUpdateTick, self._txtUpdateTimer)
		self._pendingTxtVerso = None
		self._savePositionTimer = wx.Timer(self)
		self.Bind(wx.EVT_TIMER, self._onSavePositionTick, self._savePositionTimer)

		menuBar = wx.MenuBar()
		menuArquivo = wx.Menu()
		miBuscar = menuArquivo.Append(wx.ID_FIND, "&Buscar na Bíblia\tCtrl+P", "Pesquisar na Bíblia")
		miIrPara = menuArquivo.Append(wx.ID_ANY, "Ir para &referência\tCtrl+R", "Ir diretamente para um livro, capítulo e versículo")
		miCopiar = menuArquivo.Append(wx.ID_COPY, "&Copiar seleção/versículo\tCtrl+C", "Copiar seleção de versículos ou o versículo atual")
		miLimparSelecao = menuArquivo.Append(wx.ID_ANY, "&Limpar seleção\tCtrl+Z", "Remover seleção/marcas")
		menuArquivo.AppendSeparator()
		miAdicionarNota = menuArquivo.Append(wx.ID_ANY, "&Adicionar nota\tCtrl+N", "Adicionar uma nota")
		miRemoverNota = menuArquivo.Append(wx.ID_ANY, "&Remover nota\tCtrl+Del", "Remover a nota selecionada")
		menuArquivo.AppendSeparator()
		miAdicionarFavorito = menuArquivo.Append(wx.ID_ANY, "&Adicionar favorito\tCtrl+F", "Adicionar favorito (em versículos e resultados de busca)")
		miAbrirFavoritos = menuArquivo.Append(wx.ID_ANY, "&Abrir favoritos\tCtrl+Shift+F", "Abrir favoritos (em qualquer janela)")
		miMarcarLido = menuArquivo.Append(wx.ID_ANY, "Marcar/Desmarcar capítulo como lido\tCtrl+M", "Alternar status de leitura do capítulo atual")
		miListarLidos = menuArquivo.Append(wx.ID_ANY, "Listar capítulos lidos\tCtrl+Shift+M", "Exibir histórico de capítulos lidos")
		miPlano = menuArquivo.Append(wx.ID_ANY, "Plano de leitura\tCtrl+Shift+P", "Abrir o plano de leitura da Bíblia em 1 ano")
		miIrParaDiaPlano = menuArquivo.Append(wx.ID_ANY, "Ir para o dia do plano...", "Escolher o dia do plano de leitura")
		miDevocional = menuArquivo.Append(wx.ID_ANY, "&Devocional do dia\tCtrl+D",
			"Mostra o devocional do dia da Rádio Maior Amor")
		miGerenciarBiblias = menuArquivo.Append(wx.ID_ANY, "&Gerenciar Bíblias...\tCtrl+G", "Abrir o gerenciador de versões da Bíblia")
		menuArquivo.AppendSeparator()
		miBackup = menuArquivo.Append(wx.ID_ANY, "Backup e Restauração\tCtrl+B", "Salvar ou restaurar configurações do usuário")
		menuArquivo.AppendSeparator()
		miFechar = menuArquivo.Append(wx.ID_EXIT, "&Fechar\tAlt+F4", "Fechar")

		menuNaveg = wx.Menu()
		miVoltar = menuNaveg.Append(wx.ID_BACKWARD, "&Voltar\tEsc", "Voltar")
		miAntCap = menuNaveg.Append(wx.ID_ANY, "Capítulo &Anterior\tLeft", "Capítulo anterior")
		miProxCap = menuNaveg.Append(wx.ID_ANY, "Próximo &Capítulo\tRight", "Próximo capítulo")
		miLeitura = menuNaveg.Append(wx.ID_ANY, "&Leitura contínua (toggle)\tCtrl+L", "Iniciar/Parar leitura contínua")
		miAlternarVersao = menuNaveg.Append(wx.ID_ANY, "&Alternar versão\tCtrl+T", "Alternar para a próxima versão (cíclico)")
		miIndiceLivros = menuNaveg.Append(wx.ID_ANY, "&Índice de livros\tCtrl+I", "Ir para o índice de livros")

		menuExib = wx.Menu()
		miAumentarFonte = menuExib.Append(wx.ID_ANY, "Aumentar fonte\tCtrl++", "Aumentar tamanho da fonte da leitura")
		miDiminuirFonte = menuExib.Append(wx.ID_ANY, "Diminuir fonte\tCtrl+-", "Diminuir tamanho da fonte da leitura")
		self.miTemaEscuro = menuExib.AppendCheckItem(wx.ID_ANY, "Tema escuro", "Alternar tema escuro/claro")
		self.miMostrarNumeros = menuExib.AppendCheckItem(wx.ID_ANY, "Mostrar número dos versículos",
			"Exibir ou ocultar o número na frente de cada versículo")
		self.miMostrarNumeros.Check(self.configManager.get_mostrar_numeros_versiculos())
		self.miMostrarDevocional = menuExib.AppendCheckItem(wx.ID_ANY, "Mostrar devocional do dia ao abrir",
			"Mostra o devocional do dia na primeira vez que o Open Bible é aberto em cada dia")
		self.miMostrarDevocional.Check(self.configManager.get_mostrar_devocional())
		self.miTemaEscuro.Check(self.configManager.get_tema_escuro())
		menuExib.AppendSeparator()
		self.miFalarAoIniciar = menuExib.AppendCheckItem(wx.ID_ANY, "Mostrar versículo ao iniciar", "Lê um versículo aleatório dos seus favoritos ao iniciar o NVDA")
		self.miFalarAoIniciar.Check(self.configManager.get_speak_on_startup())
		self.Bind(wx.EVT_MENU, self._onToggleSpeakOnStartup, self.miFalarAoIniciar)
		menuExib.AppendSeparator()
		self.miPerguntarContinuar = menuExib.AppendCheckItem(wx.ID_ANY, "Perguntar se deseja continuar a leitura ao abrir",
			"Se desmarcado, abre direto no índice de livros sem perguntar")
		self.miPerguntarContinuar.Check(not self.configManager.get_skip_continue_prompt())
		self.Bind(wx.EVT_MENU, self._onTogglePerguntarContinuar, self.miPerguntarContinuar)
		self.miPerguntarFechar = menuExib.AppendCheckItem(wx.ID_ANY, "Perguntar antes de fechar o Open Bible",
			"Se desmarcado, fecha direto sem perguntar")
		self.miPerguntarFechar.Check(not self.configManager.get_skip_exit_prompt())
		self.Bind(wx.EVT_MENU, self._onTogglePerguntarFechar, self.miPerguntarFechar)

		menuAjuda = wx.Menu()
		miVisitarSite = menuAjuda.Append(wx.ID_ANY, "&Github", "Abre o repositório do Open Bible no GitHub no navegador")
		miColabore = menuAjuda.Append(wx.ID_ANY, "C&olabore com o desenvolvedor",
			"Abre no navegador a página para apoiar o desenvolvimento do Open Bible")
		miSobre = menuAjuda.Append(wx.ID_ABOUT, "&Sobre", "Sobre Open Bible")

		menuBar.Append(menuArquivo, "&Arquivo")
		menuBar.Append(menuNaveg, "&Navegação")
		menuBar.Append(menuExib, "&Exibição")
		menuBar.Append(menuAjuda, "&Ajuda")
		self.SetMenuBar(menuBar)

		self.statusBar = self.CreateStatusBar(1)

		mainPanel = wx.Panel(self)
		mainSizer = wx.BoxSizer(wx.VERTICAL)

		headerSizer = wx.BoxSizer(wx.HORIZONTAL)
		self.lblContexto = wx.StaticText(mainPanel, label="")
		try:
			fontHeader = self.lblContexto.GetFont()
			fontHeader.SetPointSize(fontHeader.GetPointSize() + 4)
			fontHeader.SetWeight(wx.FONTWEIGHT_BOLD)
			self.lblContexto.SetFont(fontHeader)
		except Exception:
			pass
		headerSizer.Add(self.lblContexto, 1, wx.EXPAND | wx.ALL, 8)
		mainSizer.Add(headerSizer, 0, wx.EXPAND)

		navSizer = wx.BoxSizer(wx.HORIZONTAL)

		self._listaBox = wx.ListBox(mainPanel, style=wx.LB_SINGLE | wx.LB_ALWAYS_SB, name="Lista de seleção")
		self._listaCtrl = self._listaBox  # alias para compatibilidade
		self.lista = self._listaBox
		self._navSizer = navSizer
		navSizer.Add(self._listaBox, 1, wx.EXPAND | wx.ALL, 8)

		self.btnSizer = wx.BoxSizer(wx.VERTICAL)
		# ATENÇÃO À ORDEM: no Windows, o Tab percorre os botões na ordem em
		# que são CRIADOS, e não na ordem em que aparecem na tela. Por isso
		# os botões do versículo são criados primeiro: saindo da lista com
		# Tab, a pessoa chega direto em Copiar e Notas, e só depois na
		# navegação entre capítulos e livros.
		self.btnCopiar = wx.Button(mainPanel, label="Copiar Seleção/Versículo")
		self.btnAdicionarNota = wx.Button(mainPanel, label="Adicionar Nota")
		self.btnRemoverNota = wx.Button(mainPanel, label="Remover Nota")
		self.btnAnterior = wx.Button(mainPanel, label="Capítulo Anterior")
		self.btnMarcarLido = wx.Button(mainPanel, label="Marcar capítulo como lido")
		self.btnProximo = wx.Button(mainPanel, label="Próximo Capítulo")
		self.btnLivroAnterior = wx.Button(mainPanel, label="Livro Anterior")
		self.btnProximoLivro = wx.Button(mainPanel, label="Próximo Livro")
		self.btnBuscar = wx.Button(mainPanel, label="Buscar na Bíblia")
		self.btnFavoritos = wx.Button(mainPanel, label="Favoritos")
		self.btnPagAnterior = wx.Button(mainPanel, label="Página Anterior")
		self.btnPagProxima = wx.Button(mainPanel, label="Próxima Página")
		self.btnLimparBusca = wx.Button(mainPanel, label="Limpar Busca")
		self.btnIrParaDiaPlano = wx.Button(mainPanel, label="Ir para o dia do plano")
		# Situação do plano ("Em dia" / "N dias perdidos"): é um BOTÃO
		# de verdade, não um campo de texto — apertar ele abre os
		# detalhes da situação do plano. Só aparece na tela de um
		# dia do plano.
		self.btnStatusPlano = wx.Button(mainPanel, label="Em dia")
		self.btnContinuarPlano = wx.Button(mainPanel, label="Continuar")
		# Escolha do dia do plano: um popup (Choice) com os 365 dias,
		# em vez da lista com um dia embaixo do outro. Expande, navega
		# com as setas até o dia certo e mostra o detalhe dele na
		# mesma tela, sem Enter. Os itens são preenchidos quando o
		# plano abre (_atualizarItensEscolhaDia).
		self.escolhaDiaPlano = wx.Choice(mainPanel)
		self.escolhaDiaPlano.SetMinSize(wx.Size(220, -1))
		self.escolhaDiaPlano.Bind(wx.EVT_CHOICE, self._aoEscolherDiaPlano)

		self._gruposBotoes = []  # (StaticBox, StaticBoxSizer, [botões]) — usado pra retemar e mostrar/esconder

		def _grupo(titulo, botoes):
			box = wx.StaticBox(mainPanel, label=titulo)
			boxSizer = wx.StaticBoxSizer(box, wx.VERTICAL)
			for b in botoes:
				# Largura mínima fixa e generosa: depender só do
				# GetBestSize() dentro do StaticBoxSizer estava cortando
				# o texto dos botões mais longos ("Marcar capítulo como
				# lido", "Copiar Seleção/Versículo").
				largura_necessaria = max(220, b.GetBestSize().width + 10)
				b.SetMinSize(wx.Size(largura_necessaria, -1))
				boxSizer.Add(b, 0, wx.EXPAND | wx.ALL, 4)
			self.btnSizer.Add(boxSizer, 0, wx.EXPAND | wx.ALL, 6)
			self._gruposBotoes.append((box, boxSizer, list(botoes)))

		# Os grupos aparecem na tela na mesma ordem do Tab.
		_grupo("Versículo", [self.btnCopiar, self.btnAdicionarNota, self.btnRemoverNota])
		_grupo("Capítulo", [self.btnMarcarLido, self.btnAnterior, self.btnProximo])
		_grupo("Livro", [self.btnLivroAnterior, self.btnProximoLivro])
		_grupo("Busca", [self.btnBuscar, self.btnLimparBusca, self.btnPagAnterior, self.btnPagProxima])
		_grupo("Favoritos", [self.btnFavoritos])
		_grupo("Plano de leitura", [self.btnIrParaDiaPlano, self.btnStatusPlano, self.btnContinuarPlano])
		# O popup fica no topo do grupo "Plano de leitura", por isso
		# some junto com ele fora do plano (o _updateVisibleButtons
		# esconde o grupo inteiro quando nenhum botão dele está
		# visível).
		self._gruposBotoes[-1][1].Insert(0, self.escolhaDiaPlano, 0, wx.EXPAND | wx.ALL, 4)

		navSizer.Add(self.btnSizer, 0, wx.EXPAND | wx.ALL, 4)
		mainSizer.Add(navSizer, 3, wx.EXPAND)

		# Sem rótulo próprio, o leitor de tela usa o texto do controle
		# criado imediatamente antes deste (o último botão da fileira
		# acima) como nome acessível — o NVDA anunciava "Favoritos"
		# (ou outro botão qualquer) ao entrar na área de leitura, em
		# vez de dizer do que se trata. O parâmetro name= do wx não
		# resolve isso: é só um nome interno da biblioteca, não o nome
		# acessível de verdade.
		self.lblLeitura = wx.StaticText(mainPanel, label="Leitura:")
		mainSizer.Add(self.lblLeitura, 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)

		self.txtLeitura = wx.TextCtrl(
			mainPanel,
			style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2,
			name="Área de leitura e contexto"
		)
		self._temaEscuroAtivo = self.configManager.get_tema_escuro()
		self._aplicarTema(escuro=self._temaEscuroAtivo)

		try:
			fontRead = self.txtLeitura.GetFont()
			fontRead.SetPointSize(max(18, fontRead.GetPointSize()))
			self.txtLeitura.SetFont(fontRead)
		except Exception:
			pass

		self.txtLeitura.SetInsertionPoint(0)
		mainSizer.Add(self.txtLeitura, 1, wx.EXPAND | wx.ALL, 8)

		mainPanel.SetSizer(mainSizer)

		self._versosLista = []
		self._notasLista = []
		self._temHeaderNotas = False
		self._versosSelecionados = []

		self.Bind(wx.EVT_CHAR_HOOK, self.onChar)
		self._listaBox.Bind(wx.EVT_LISTBOX_DCLICK, lambda e: self.abrir())
		self._listaBox.Bind(wx.EVT_KEY_DOWN, self.onKeyDown)
		self._listaBox.Bind(wx.EVT_LISTBOX, self._onListSelectionChanged)
		self.Bind(wx.EVT_CLOSE, self._onCloseSaveLastPosition)

		self.btnAnterior.Bind(wx.EVT_BUTTON, lambda e: self.capituloAnterior())
		self.btnLivroAnterior.Bind(wx.EVT_BUTTON, lambda e: self.livroAnterior())
		self.btnProximoLivro.Bind(wx.EVT_BUTTON, lambda e: self.proximoLivro())
		self.btnMarcarLido.Bind(wx.EVT_BUTTON, lambda e: self.toggleMarcarCapituloLido())
		self.btnProximo.Bind(wx.EVT_BUTTON, lambda e: self.proximoCapitulo())
		self.btnCopiar.Bind(wx.EVT_BUTTON, lambda e: self._copyMarkedOrSelected())
		self.btnAdicionarNota.Bind(wx.EVT_BUTTON, lambda e: self.adicionarNota())
		self.btnRemoverNota.Bind(wx.EVT_BUTTON, lambda e: self.removerNota())
		self.btnBuscar.Bind(wx.EVT_BUTTON, lambda e: self.buscar())
		self.btnFavoritos.Bind(wx.EVT_BUTTON, lambda e: self.mostrarFavoritos())
		self.btnPagAnterior.Bind(wx.EVT_BUTTON, lambda e: self.paginaAnterior() if self.nivel == "busca" else self.paginaFavoritosAnterior())
		self.btnPagProxima.Bind(wx.EVT_BUTTON, lambda e: self.paginaProxima() if self.nivel == "busca" else self.paginaFavoritosProxima())
		self.btnLimparBusca.Bind(wx.EVT_BUTTON, lambda e: self.limparBusca())
		self.btnIrParaDiaPlano.Bind(wx.EVT_BUTTON, lambda e: self.irParaDiaPlano())
		self.btnStatusPlano.Bind(wx.EVT_BUTTON, lambda e: self._mostrarDetalhesStatusPlano())
		self.btnContinuarPlano.Bind(wx.EVT_BUTTON, lambda e: self.continuarPlanoDia())

		self.Bind(wx.EVT_MENU, lambda e: self.buscar(), miBuscar)
		self.Bind(wx.EVT_MENU, lambda e: self.irParaReferencia(), miIrPara)
		self.Bind(wx.EVT_MENU, lambda e: self._copyMarkedOrSelected(), miCopiar)
		self.Bind(wx.EVT_MENU, lambda e: self._clearMarks_global(), miLimparSelecao)
		self.Bind(wx.EVT_MENU, lambda e: self.adicionarNota(), miAdicionarNota)
		self.Bind(wx.EVT_MENU, lambda e: self.removerNota(), miRemoverNota)
		self.Bind(wx.EVT_MENU, lambda e: self.adicionarFavoritoAtual(), miAdicionarFavorito)
		self.Bind(wx.EVT_MENU, lambda e: self._navToFavoritos(), miAbrirFavoritos)
		self.Bind(wx.EVT_MENU, lambda e: self.toggleMarcarCapituloLido(), miMarcarLido)
		self.Bind(wx.EVT_MENU, lambda e: self._navToLidos(), miListarLidos)
		self.Bind(wx.EVT_MENU, lambda e: self.abrirPlano(), miPlano)
		self.Bind(wx.EVT_MENU, lambda e: self.irParaDiaPlano(), miIrParaDiaPlano)
		self.Bind(wx.EVT_MENU, lambda e: self.voltar(), miVoltar)
		self.Bind(wx.EVT_MENU, lambda e: self.capituloAnterior(), miAntCap)
		self.Bind(wx.EVT_MENU, lambda e: self.proximoCapitulo(), miProxCap)
		self.Bind(wx.EVT_MENU, lambda e: self._toggleLeitura(), miLeitura)
		self.Bind(wx.EVT_MENU, lambda e: self._alternarVersaoCiclico(), miAlternarVersao)
		self.Bind(wx.EVT_MENU, lambda e: self.mostrarLivros(), miIndiceLivros)
		self.Bind(wx.EVT_MENU, lambda e: self.abrirDialogoBackup(None), miBackup)
		self.Bind(wx.EVT_MENU, lambda e: webbrowser.open("https://github.com/leandro-sds/Open_Bible/"), miVisitarSite)
		self.Bind(wx.EVT_MENU, lambda e: self.sobre(), miSobre)
		self.Bind(wx.EVT_MENU, lambda e: self.Close(), miFechar)
		self.Bind(wx.EVT_MENU, lambda e: self.abrirGerenciadorBiblias(), miGerenciarBiblias)
		self.Bind(wx.EVT_MENU, lambda e: self._ajustarFonte(1), miAumentarFonte)
		self.Bind(wx.EVT_MENU, lambda e: self._ajustarFonte(-1), miDiminuirFonte)
		self.Bind(wx.EVT_MENU, self._onToggleDarkMode, self.miTemaEscuro)
		self.Bind(wx.EVT_MENU, self._onToggleNumerosVersiculos, self.miMostrarNumeros)
		self.Bind(wx.EVT_MENU, lambda e: self.abrirDevocional(), miDevocional)
		self.Bind(wx.EVT_MENU, self._onToggleMostrarDevocional, self.miMostrarDevocional)
		self.Bind(wx.EVT_MENU, lambda e: self._abrirColabore(), miColabore)

		self.Bind(wx.EVT_SHOW, self._onShowEnsureFocus)
		self.Bind(wx.EVT_ACTIVATE, self._onActivateEnsureFocus)

		accel_tbl = wx.AcceleratorTable([
			(wx.ACCEL_CTRL, ord('P'), miBuscar.GetId()),
			(wx.ACCEL_CTRL, ord('R'), miIrPara.GetId()),
			(wx.ACCEL_CTRL, ord('C'), miCopiar.GetId()),
			(wx.ACCEL_CTRL, ord('N'), miAdicionarNota.GetId()),
			(wx.ACCEL_CTRL, wx.WXK_DELETE, miRemoverNota.GetId()),
			(wx.ACCEL_CTRL, ord('F'), miAdicionarFavorito.GetId()),
			(wx.ACCEL_CTRL | wx.ACCEL_SHIFT, ord('F'), miAbrirFavoritos.GetId()),
			(wx.ACCEL_CTRL, ord('M'), miMarcarLido.GetId()),
			(wx.ACCEL_CTRL | wx.ACCEL_SHIFT, ord('M'), miListarLidos.GetId()),
			(wx.ACCEL_CTRL | wx.ACCEL_SHIFT, ord('P'), miPlano.GetId()),
			(wx.ACCEL_CTRL, ord('G'), miGerenciarBiblias.GetId()),
			(wx.ACCEL_CTRL, ord('B'), miBackup.GetId()),
			(wx.ACCEL_CTRL, ord('D'), miDevocional.GetId()),
			(wx.ACCEL_ALT, wx.WXK_F4, miFechar.GetId()),
			(wx.ACCEL_NORMAL, wx.WXK_ESCAPE, miVoltar.GetId()),
		])
		self.SetAcceleratorTable(accel_tbl)

		self._startupWillShowContinuePrompt = False
		try:
			if not self.configManager.get_skip_continue_prompt():
				_livro, _capitulo = self.configManager.get_last_position(self.versaoAtual)
				if _livro and _capitulo:
					self._startupWillShowContinuePrompt = True
		except Exception:
			self._startupWillShowContinuePrompt = False

		self.mostrarLivros(announce=not self._startupWillShowContinuePrompt)
		self.CenterOnScreen()
		self.Show()
		wx.CallAfter(self._ensureListFocus)

		# Devocional do dia: começa a baixar em segundo plano logo depois
		# de abrir, e só aparece quando nenhuma outra pergunta estiver na
		# tela (continuar leitura).
		self._devocionalEstado = None
		if devocional_rma is not None:
			try:
				self._devocionalEstado = devocional_rma.Estado(os.path.join(NVDA_CONFIG_BASE, "devocional.json"))
			except Exception:
				self._devocionalEstado = None
		self._devocionalBuscando = False
		self._devocionalAberto = False
		wx.CallLater(2500, self._devocionalAoIniciar)

		if self.planManager.foi_iniciado() and self.planManager.total_dias():
			# Quem já iniciou o plano quer só a leitura do plano:
			# abre direto na tela do plano, sem a pergunta de
			# continuar a leitura nem a lista de livros. O Esc
			# volta para a lista de livros, e o Ctrl+Shift+P
			# continua abrindo o plano normalmente. Não abre o
			# plano sozinho ao ligar o NVDA — só quando a pessoa
			# abre o Open Bible.
			wx.CallAfter(self.abrirPlano)
		elif self.configManager.get_skip_continue_prompt():
			# Aguarda o NVDA terminar de ler o título "Open Bible – NomeDaVersão".
			# Estimativa: 1200ms base + 60ms por caractere do nome da versão.
			_titulo_len = len(self.versaoAtual) if self.versaoAtual else 0
			_delay_inicio = 1200 + _titulo_len * 60
			wx.CallLater(_delay_inicio, self._sequenciaBoasVindasSeNecessario)
		else:
			wx.CallAfter(self._promptContinuarLeituraSeExistir)

	def _sequenciaBoasVindasSeNecessario(self):
		# Boas-vindas removidas: o NVDA já anuncia o título da janela
		# e a lista de livros ao focar. Nada mais a fazer.
		self._precisaBoasVindas = False

	def abrirDialogoBackup(self, event):
		self._pararLeituraSeAtiva()
		dlg = wx.MessageDialog(
			self,
			"O que deseja fazer?\n\nCriar Backup: Salva suas configurações, favoritos, notas e histórico.\nRestaurar Backup: Carrega um arquivo salvo anteriormente.",
			"Backup e Restauração",
			wx.YES_NO | wx.CANCEL | wx.ICON_QUESTION
		)
		dlg.SetYesNoLabels("Criar Backup", "Restaurar Backup")

		res = dlg.ShowModal()
		dlg.Destroy()

		if res == wx.ID_YES:
			self._realizarBackup()
		elif res == wx.ID_NO:
			self._restaurarBackup()

	def _realizarBackup(self):
		# Pergunta ANTES do diálogo de salvar, em vez de tentar encaixar
		# uma caixa de marcação dentro do seletor de arquivo nativo do
		# Windows — mais simples e mais confiável com leitor de tela.
		incluirBiblias = wx.MessageBox(
			"Deseja incluir suas Bíblias no backup, além de favoritos, "
			"anotações e configurações?\n\n"
			"Isso deixa o arquivo bem maior, mas garante que você recupera "
			"exatamente as versões que tinha, mesmo as que não vêm por "
			"padrão no addon.",
			"Incluir Bíblias no backup?", wx.YES_NO | wx.ICON_QUESTION, self) == wx.YES

		default_name = f"backup_openbible_{datetime.date.today()}.zip"
		fd = wx.FileDialog(
			self, "Salvar Backup",
			wildcard="Arquivo ZIP (*.zip)|*.zip",
			defaultFile=default_name,
			style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT
		)

		if fd.ShowModal() == wx.ID_OK:
			path = fd.GetPath()
			try:
				# A pasta de dados pode ainda não existir (primeiro uso do
				# addon). Sem isso, o os.listdir abaixo estourava.
				os.makedirs(NVDA_CONFIG_BASE, exist_ok=True)
				arquivosDados = [f for f in os.listdir(NVDA_CONFIG_BASE) if f.lower().endswith(".json")]

				arquivosBiblias = []
				if incluirBiblias:
					bibliasDir = self.bibleManager.bibliasDir
					if os.path.isdir(bibliasDir):
						arquivosBiblias = [f for f in os.listdir(bibliasDir) if f.lower().endswith(".json")]

				if not arquivosDados and not arquivosBiblias:
					wx.MessageBox(
						"Não há nada para salvar ainda: nenhum favorito, anotação "
						"ou configuração foi criado até agora.",
						"Open Bible", wx.OK | wx.ICON_INFORMATION)
					fd.Destroy()
					return

				# Cada grupo fica numa subpasta dentro do zip (dados/ e
				# biblias/) — é isso que permite, na hora de restaurar,
				# saber pra qual pasta cada arquivo deve voltar.
				with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as zf:
					for filename in arquivosDados:
						full_path = os.path.join(NVDA_CONFIG_BASE, filename)
						zf.write(full_path, arcname=f"dados/{filename}")
					for filename in arquivosBiblias:
						full_path = os.path.join(self.bibleManager.bibliasDir, filename)
						zf.write(full_path, arcname=f"biblias/{filename}")

				msg = f"Backup criado com sucesso!\n\n{len(arquivosDados)} arquivo(s) de dados"
				if incluirBiblias:
					msg += f" e {len(arquivosBiblias)} Bíblia(s)"
				msg += f" salvos em:\n{path}"
				wx.MessageBox(msg, "Open Bible", wx.OK | wx.ICON_INFORMATION)
			except Exception as e:
				wx.MessageBox(f"Erro ao criar backup: {e}", "Erro", wx.OK | wx.ICON_ERROR)
		fd.Destroy()

	def _restaurarBackup(self):
		fd = wx.FileDialog(
			self, "Selecionar Backup para Restaurar",
			wildcard="Arquivo ZIP (*.zip)|*.zip",
			style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST
		)

		if fd.ShowModal() == wx.ID_OK:
			path = fd.GetPath()
			try:
				with zipfile.ZipFile(path, 'r') as zf:
					has_json = any(f.endswith('.json') for f in zf.namelist())
					if not has_json:
						raise ValueError("O arquivo ZIP não parece conter dados do Open Bible.")

					# Pré-checagem: esse backup tem Bíblias dentro? Isso
					# decide se vale a pena perguntar antes de mexer na
					# pasta de Bíblias — sem essa pergunta, restaurar só
					# SOMARIA os arquivos do backup aos que já existem,
					# em vez de trazer de volta exatamente a coleção que
					# a pessoa tinha (uma Bíblia removida antes do backup,
					# mas presente na instalação atual, ficaria pra trás
					# em vez de sumir de novo).
					tem_biblias_no_zip = any(
						n.replace("\\", "/").split("/")[0].lower() == "biblias"
						and n.lower().endswith(".json")
						for n in zf.namelist() if isinstance(n, str)
					)

					substituirBiblias = False
					if tem_biblias_no_zip:
						substituirBiblias = wx.MessageBox(
							"Este backup contém Bíblias.\n\n"
							"Restaurá-las vai SUBSTITUIR toda a sua coleção atual "
							"pela do backup — qualquer versão que você tenha hoje "
							"e não esteja neste backup será removida, exatamente "
							"como estava no momento em que o backup foi feito.\n\n"
							"Deseja restaurar as Bíblias também?",
							"Restaurar Bíblias?", wx.YES_NO | wx.ICON_WARNING, self) == wx.YES

					def _safe_extract_backup_zip(zfLocal, destinoDados, destinoBiblias, substituirBiblias):
						destinoDadosAbs = os.path.abspath(destinoDados)
						if not _ensure_dir(destinoDadosAbs):
							raise FileNotFoundError("Não foi possível acessar a pasta de configuração do NVDA. Feche e reabra o NVDA e tente novamente.")
						destinoBibliasAbs = os.path.abspath(destinoBiblias)
						_ensure_dir(destinoBibliasAbs)  # se falhar aqui, só as bíblias do backup são puladas

						if substituirBiblias:
							# Antes de apagar qualquer coisa, confere se o
							# backup tem pelo menos uma Bíblia que abre. Sem
							# isso, um backup com Bíblias danificadas apagava
							# a coleção atual e deixava a pessoa sem nenhuma.
							tem_biblia_utilizavel = False
							for infoTeste in zfLocal.infolist():
								nomeTeste = infoTeste.filename.replace("\\", "/")
								if nomeTeste.split("/")[0].lower() != "biblias" or not nomeTeste.lower().endswith(".json"):
									continue
								try:
									dadosTeste = json.loads(zfLocal.read(infoTeste).decode("utf-8-sig"))
									if isinstance(dadosTeste, list) and dadosTeste:
										tem_biblia_utilizavel = True
										break
								except Exception:
									continue
							if not tem_biblia_utilizavel:
								raise ValueError(
									"As Bíblias deste backup não puderam ser abertas. "
									"Nada foi alterado.")

						if substituirBiblias:
							# Limpa a coleção atual ANTES de repor — é isso
							# que torna a restauração uma substituição de
							# verdade, e não uma soma por cima do que já
							# estava instalado.
							try:
								for antigo in os.listdir(destinoBibliasAbs):
									if antigo.lower().endswith(".json"):
										try:
											os.remove(os.path.join(destinoBibliasAbs, antigo))
										except Exception:
											pass
							except Exception:
								pass

						extraiu = False
						biblias_restauradas = 0
						for info in zfLocal.infolist():
							nome = info.filename
							if not isinstance(nome, str) or not nome.lower().endswith(".json"):
								continue
							nome = nome.replace("\\", "/")
							if nome.startswith("/") or re.match(r"^[a-zA-Z]:", nome):
								continue
							partes = [p for p in nome.split("/") if p not in ("", ".")]
							if any(p == ".." for p in partes):
								continue
							if not partes:
								continue

							# A subpasta dentro do zip ("dados/" ou "biblias/")
							# diz pra onde o arquivo deve voltar. Backups
							# antigos, feitos antes dessa separação existir,
							# não têm subpasta nenhuma — nesse caso, o
							# comportamento de sempre é mantido: tudo vai
							# para a pasta de dados.
							base = os.path.basename(nome)
							if not base.lower().endswith(".json"):
								continue

							ehBiblia = len(partes) > 1 and partes[0].lower() == "biblias"
							if ehBiblia:
								if not substituirBiblias:
									continue  # usuário optou por não restaurar Bíblias
								destinoAbs = destinoBibliasAbs
							else:
								destinoAbs = destinoDadosAbs

							dest = os.path.abspath(os.path.join(destinoAbs, base))
							if not dest.startswith(destinoAbs + os.sep):
								continue
							os.makedirs(os.path.dirname(dest), exist_ok=True)
							with zfLocal.open(info, "r") as origem, open(dest, "wb") as saida:
								shutil.copyfileobj(origem, saida)
							extraiu = True
							if ehBiblia:
								biblias_restauradas += 1
						return extraiu, biblias_restauradas

					extraiu, biblias_restauradas = _safe_extract_backup_zip(
						zf, NVDA_CONFIG_BASE, self.bibleManager.bibliasDir, substituirBiblias)
					if not extraiu:
						raise ValueError("Nenhum arquivo JSON válido foi encontrado no backup.")

					if biblias_restauradas:
						# Bíblias novas podem ter chegado — a lista de
						# versões precisa ser lida de novo do disco.
						try:
							self.bibleManager.versoes = self.bibleManager._detectarVersoes()
						except Exception:
							pass

				self.configManager = ConfigManager()
				self.favoritesManager = FavoritesManager()
				self.readManager = ReadChaptersManager()

				versao = self.configManager.get_version()
				if versao and versao in self.bibleManager.listar_nomes():
					try:
						self.biblia = self.bibleManager.carregar(versao)
						self.versaoAtual = versao
					except Exception:
						pass

				self.notesManager = NotesManager(self.versaoAtual)
				self.notas = self.notesManager.all()
				self._buildNotesIndex()
				self.favoritos = self.favoritesManager.all()
				self.lidosLista = self.readManager.all()

				# As configurações restauradas precisam ser REAPLICADAS na
				# interface. Sem isto, o backup era lido corretamente do
				# arquivo mas a tela continuava com o tema antigo e os
				# itens de menu desatualizados — dando a impressão de que
				# a restauração não tinha funcionado.
				try:
					escuroRestaurado = self.configManager.get_tema_escuro()
					self._temaEscuroAtivo = escuroRestaurado
					self.miTemaEscuro.Check(escuroRestaurado)
					self._alternarTema(escuroRestaurado)
				except Exception:
					pass
				try:
					self.miPerguntarContinuar.Check(not self.configManager.get_skip_continue_prompt())
					self.miPerguntarFechar.Check(not self.configManager.get_skip_exit_prompt())
				except Exception:
					pass

				wx.MessageBox("Backup restaurado com sucesso! O Open Bible foi atualizado.", "Open Bible", wx.OK | wx.ICON_INFORMATION)
				self.mostrarLivros()

			except Exception as e:
				wx.MessageBox(f"Erro ao restaurar backup: {e}", "Erro", wx.OK | wx.ICON_ERROR)
		fd.Destroy()

	def _onToggleSpeakOnStartup(self, event):
		estado = self.miFalarAoIniciar.IsChecked()
		self.configManager.set_speak_on_startup(estado)
		msg = "Versículo ao iniciar: Ativado" if estado else "Versículo ao iniciar: Desativado"
		wx.CallLater(150, lambda: self.anunciar(msg))

	def _onToggleDarkMode(self, event):
		is_checked = self.miTemaEscuro.IsChecked()
		self._alternarTema(is_checked)
		self.configManager.set_tema_escuro(is_checked)
		msg = "Tema escuro ativado" if is_checked else "Tema claro ativado"
		wx.CallLater(150, lambda: self.anunciar(msg))

	def _onToggleNumerosVersiculos(self, event):
		mostrar = self.miMostrarNumeros.IsChecked()
		self.configManager.set_mostrar_numeros_versiculos(mostrar)
		# Atualiza na hora a lista de versículos (a que se navega com as
		# setas), sem perder a posição atual.
		try:
			if getattr(self, "nivel", None) == "versiculos" and getattr(self, "_versosLista", None):
				sel = self.lista.GetSelection()
				self.lista.Freeze()
				for i, v in enumerate(self._versosLista):
					self.lista.SetString(
						i, self._formatVersoLine(v, any(s is v for s in self._versosSelecionados))
					)
				self.lista.Thaw()
				if sel != wx.NOT_FOUND:
					self.lista.SetSelection(sel)
				try:
					self._renderLeituraCapitulo(
						self.livroAtual, self.capituloAtual,
						[self._formatVersoLine(v, any(s is v for s in self._versosSelecionados)) for v in self._versosLista],
						getattr(self, "_notasLista", []),
					)
				except Exception:
					pass
		except Exception:
			pass
		msg = "Mostrando o número dos versículos" if mostrar else "Ocultando o número dos versículos"
		wx.CallLater(150, lambda: self.anunciar(msg))

	# ------------------------------------------------------------ devocional

	def _onToggleMostrarDevocional(self, event):
		ligado = self.miMostrarDevocional.IsChecked()
		self.configManager.set_mostrar_devocional(ligado)
		self.anunciar("Devocional do dia ao iniciar " + ("ativado" if ligado else "desativado"))

	def _devocionalAoIniciar(self):
		if devocional_rma is None or self._devocionalEstado is None:
			return
		try:
			if not self.configManager.get_mostrar_devocional():
				return
			hoje = datetime.date.today().isoformat()
			if self._devocionalEstado.ultima_auto == hoje:
				return
		except Exception:
			return
		self._buscarDevocional(automatico=True)

	def abrirDevocional(self):
		"""Ctrl+D ou menu Arquivo: abre o devocional a qualquer hora."""
		if devocional_rma is None or self._devocionalEstado is None:
			wx.MessageBox("O devocional do dia não está disponível nesta instalação do Open Bible.",
				"Devocional do dia", wx.OK | wx.ICON_WARNING, self)
			return
		if self._devocionalBuscando or self._devocionalAberto:
			return
		hoje = datetime.date.today().isoformat()
		guardado = self._devocionalEstado.cache_de_hoje(hoje)
		if guardado and self._devocionalEstado.ultima_contagem == hoje:
			# Já baixado e contado hoje: abre na hora, mesmo sem internet.
			self._exibirDevocional(guardado)
			return
		self.anunciar("Buscando o devocional do dia...")
		self._buscarDevocional(automatico=False)

	def _buscarDevocional(self, automatico):
		self._devocionalBuscando = True
		hoje = datetime.date.today().isoformat()
		# Como no complemento: avisa o site para somar uma leitura, uma vez
		# por dia neste computador, só quando a janela vai mesmo abrir.
		contar = self._devocionalEstado.ultima_contagem != hoje

		def _tarefa():
			try:
				dev = devocional_rma.obter_devocional(contar=contar)
			except devocional_rma.SemDevocional as e:
				wx.CallAfter(self._devocionalSemConteudo, automatico, hoje, str(e))
				return
			except Exception as e:
				wx.CallAfter(self._devocionalFalhou, automatico, hoje)
				return
			wx.CallAfter(self._devocionalChegou, automatico, hoje, dev, contar)

		threading.Thread(target=_tarefa, daemon=True, name="devocionalOpenBible").start()

	def _devocionalChegou(self, automatico, hoje, dev, contou):
		self._devocionalBuscando = False
		est = self._devocionalEstado
		if contou and dev.get("fonte") == "api":
			est.ultima_contagem = hoje
		est.guardar(dev, hoje)
		self._exibirDevocional(dev, automatico=automatico)

	def _devocionalSemConteudo(self, automatico, hoje, mensagem):
		self._devocionalBuscando = False
		if automatico:
			# Sem devocional hoje: não incomoda e não tenta de novo hoje.
			self._devocionalEstado.ultima_auto = hoje
			self._devocionalEstado.salvar()
		else:
			wx.MessageBox(mensagem, "Devocional do dia", wx.OK | wx.ICON_INFORMATION, self)

	def _devocionalFalhou(self, automatico, hoje):
		self._devocionalBuscando = False
		if automatico:
			# Sem internet ao abrir: fica em silêncio. Tenta de novo na
			# próxima vez que o programa for aberto hoje.
			return
		guardado = self._devocionalEstado.cache_de_hoje(hoje)
		if guardado:
			self._exibirDevocional(guardado)
			return
		wx.MessageBox("Não foi possível baixar o devocional do dia. Verifique a conexão com a internet.",
			"Devocional do dia", wx.OK | wx.ICON_WARNING, self)

	def _haJanelaModalAberta(self):
		for janela in list(wx.GetTopLevelWindows()):
			if janela is not self and isinstance(janela, wx.Dialog) and janela.IsShown() and janela.IsModal():
				return True
		return False

	def _exibirDevocional(self, dev, automatico=False, tentativas=0):
		# Na abertura, espera a pergunta de continuar a leitura ou o aviso
		# de atualização serem respondidos antes de mostrar o devocional.
		# IsActive: também espera a pessoa voltar para o Open Bible, se ela
		# tiver ido para outro programa, e não abre por cima de uma
		# mensagem do Windows que esteja na tela.
		if automatico and (self._haJanelaModalAberta() or not self.IsShown() or not self.IsActive()):
			if tentativas < 600:  # até uns 7 minutos esperando
				wx.CallLater(700, self._exibirDevocional, dev, True, tentativas + 1)
			return
		if self._devocionalAberto:
			return
		hoje = datetime.date.today().isoformat()
		# Abrir à mão também conta: não abre de novo sozinho mais tarde.
		self._devocionalEstado.ultima_auto = hoje
		self._devocionalEstado.salvar()
		self._pararLeituraSeAtiva()
		alvo = resolver_referencia_devocional(dev.get("referencia"), self.bibleManager.bible_tree)
		self._devocionalAberto = True
		try:
			dlg = DialogoDevocional(self, dev, alvo)
			resposta = dlg.ShowModal()
			dlg.Destroy()
		finally:
			self._devocionalAberto = False
		if resposta == DialogoDevocional.ID_IR_VERSICULO and alvo:
			self._irParaVersiculosDevocional(*alvo)
		else:
			wx.CallAfter(self._ensureListFocus)

	def _irParaVersiculosDevocional(self, sigla, cap, versos):
		self._push_navigation_state()
		self.mostrarVersiculos(sigla, cap)
		posicoes = [i for i, v in enumerate(self._versosLista) if v["versiculo"] in versos]
		if not posicoes:
			return
		if len(posicoes) > 1:
			# Um trecho (ex.: 16 a 18): já deixa todos selecionados, para
			# copiar ou gerar imagem direto.
			self._versosSelecionados = [self._versosLista[i] for i in posicoes]
			for i in posicoes:
				try:
					self.lista.SetString(i, self._formatVersoLine(self._versosLista[i], True))
				except Exception:
					pass
		pos = posicoes[0]
		self.lista.SetSelection(pos)
		self.lista.EnsureVisible(pos)
		self.lista.SetFocus()
		v = self._versosLista[pos]
		self.anunciar(f"{v['versiculo']}: {v['texto']}")

	def _abrirColabore(self):
		"""Abre a página de colaboração no navegador padrão. Só acontece
		quando a pessoa escolhe a opção — nada de avisos automáticos."""
		try:
			webbrowser.open(URL_COLABORE)
			self.anunciar("Abrindo a página de colaboração no navegador.")
		except Exception:
			wx.MessageBox(
				"Não consegui abrir o navegador. O endereço é:\n\n" + URL_COLABORE,
				"Colabore com o desenvolvedor", wx.OK | wx.ICON_INFORMATION)


	def _onTogglePerguntarContinuar(self, event):
		perguntar = self.miPerguntarContinuar.IsChecked()
		self.configManager.set_skip_continue_prompt(not perguntar)
		msg = "Vai perguntar se deseja continuar a leitura ao abrir" if perguntar \
			else "Não vai mais perguntar — vai abrir direto no índice de livros"
		wx.CallLater(150, lambda: self.anunciar(msg))

	def _onTogglePerguntarFechar(self, event):
		perguntar = self.miPerguntarFechar.IsChecked()
		self.configManager.set_skip_exit_prompt(not perguntar)
		msg = "Vai perguntar antes de fechar o Open Bible" if perguntar \
			else "Não vai mais perguntar — vai fechar direto"
		wx.CallLater(150, lambda: self.anunciar(msg))

	def _aplicarTema(self, escuro=True):
		try:
			if escuro:
				bg = wx.Colour(30, 30, 30)
				fg = wx.Colour(255, 255, 255)
				acc = wx.Colour(45, 45, 45)
			else:
				bg = wx.Colour(245, 245, 245)
				fg = wx.Colour(20, 20, 20)
				acc = wx.Colour(230, 230, 230)

			self.SetBackgroundColour(bg)
			self.lblContexto.SetForegroundColour(fg)
			self.lblContexto.SetBackgroundColour(bg)
			self.lblLeitura.SetForegroundColour(fg)
			self.lblLeitura.SetBackgroundColour(bg)
			self._listaBox.SetBackgroundColour(acc)
			self._listaBox.SetForegroundColour(fg)
			self.txtLeitura.SetBackgroundColour(bg)
			self.txtLeitura.SetForegroundColour(fg)

			for box, boxSizer, botoes in getattr(self, "_gruposBotoes", []):
				try:
					box.SetForegroundColour(fg)
					box.SetBackgroundColour(bg)
				except Exception:
					pass
				for b in botoes:
					try:
						b.SetBackgroundColour(acc)
						b.SetForegroundColour(fg)
					except Exception:
						pass

			self.Refresh()
		except Exception:
			pass

	def _trocarLista(self, usarListBox):
		# Lista única — nada a fazer
		self.lista = self._listaBox

	def _alternarTema(self, checked):
		try:
			self._temaEscuroAtivo = checked
			self._aplicarTema(self._temaEscuroAtivo)
		except Exception:
			pass

	def _ajustarFonte(self, delta):
		try:
			font = self.txtLeitura.GetFont()
			newSize = max(10, font.GetPointSize() + delta)
			font.SetPointSize(newSize)
			self.txtLeitura.SetFont(font)
			self.anunciar(f"Fonte tamanho: {newSize}")
		except Exception:
			pass

	def _onTxtUpdateTick(self, event):
		timer_id = event.GetId()
		if timer_id == self._txtUpdateTimer.GetId():
			if self._pendingTxtVerso is not None:
				try:
					self.txtLeitura.Freeze()
					self.txtLeitura.SetValue(self._pendingTxtVerso)
					self.txtLeitura.ShowPosition(0)
					self.txtLeitura.Thaw()
				except Exception:
					pass
				self._pendingTxtVerso = None
		else:
			event.Skip()

	def _onSavePositionTick(self, event):
		timer_id = event.GetId()
		if timer_id == self._savePositionTimer.GetId():
			try:
				livro = self.livroAtual
				capitulo = self.capituloAtual
				if livro and capitulo:
					self.configManager.set_last_position(self.versaoAtual, livro, capitulo)
			except Exception:
				pass
		else:
			event.Skip()

	def _buildNotesIndex(self):
		self.indexNotasPorLivro.clear()
		self.indexNotasPorLivro = defaultdict(list)
		for n in self.notas:
			if isinstance(n, dict) and {"livro", "capitulo", "nota"} <= set(n.keys()):
				self.indexNotasPorLivro[n["livro"]].append(n)

	def _ensureListFocus(self):
		try:
			if self.lista.GetCount() > 0 and self.lista.GetSelection() == wx.NOT_FOUND:
				self.lista.SetSelection(0)
				self.lista.EnsureVisible(0)
			self.lista.SetFocus()
		except Exception:
			pass

	def _onShowEnsureFocus(self, event):
		event.Skip()
		if self.IsShown():
			wx.CallAfter(self._ensureListFocus)

	def _onActivateEnsureFocus(self, event):
		event.Skip()
		if event.GetActive():
			wx.CallAfter(self._ensureListFocus)

	def anunciar(self, msg):
		if ui:
			try:
				ui.message(msg)
			except Exception:
				pass

	def _atualizarContexto(self, livro=None, capitulo=None, versiculo=None):
		nomeLivro = NOMES_LIVROS.get(livro or self.livroAtual, livro or self.livroAtual) or ""
		cap = capitulo if capitulo is not None else self.capituloAtual
		texto = f"{nomeLivro}" + (f" — capítulo {cap}" if cap else "")
		try:
			self.lblContexto.SetLabel(texto)
		except Exception:
			pass
		try:
			if hasattr(self, "statusBar") and self.statusBar:
				partes = []
				if self.versaoAtual:
					partes.append(f"Versão: {self.versaoAtual}")
				if texto:
					partes.append(texto)
				if versiculo is not None:
					partes.append(f"Versículo {versiculo}")
				self.statusBar.SetStatusText("  |  ".join(partes))
		except Exception:
			pass

	def sobre(self):
		info = (
			"Open Bible\n\n"
			"Este programa foi idealizado e desenvolvido por Leandro Souza "
			"com o objetivo de tornar a Palavra de Deus verdadeiramente "
			"acessível às pessoas com deficiência visual, que não podem "
			"ler a Bíblia impressa.\n\n"
			"Navegue por livros, capítulos e versículos, pesquise termos, "
			"copie textos, crie favoritos e anotações — tudo pelo teclado "
			"e com suporte a leitores de tela.\n\n"
			"Pressione F1 para ver a lista completa de atalhos.\n\n"
			"O Open Bible é gratuito. Se ele faz diferença para você e "
			"quiser ajudar a mantê-lo, use a opção Colabore com o "
			"desenvolvedor, no menu Ajuda.\n\n"
			"Faça bom proveito, e que Deus te abençoe!"
		)
		dlg = wx.MessageDialog(self, info, "Sobre o Open Bible", wx.OK | wx.ICON_INFORMATION)
		dlg.ShowModal()
		dlg.Destroy()

	def _limparSelecao(self):
		self._versosSelecionados = []
		try:
			self.txtLeitura.SetValue("")
		except Exception:
			pass

	def _resetMarksForLevel(self):
		self._markedIndices = set()

	def mostrarAjudaRapida(self):
		dlg = wx.Dialog(self, title="Ajuda rápida – Atalhos", style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		vbox = wx.BoxSizer(wx.VERTICAL)

		lbl = wx.StaticText(dlg, label="Navegue com as setas. Esc fecha.")
		vbox.Add(lbl, 0, wx.ALL, 8)

		lc = wx.ListCtrl(dlg, style=wx.LC_REPORT | wx.LC_SINGLE_SEL, name="Lista de atalhos")
		lc.InsertColumn(0, "Atalho")
		lc.InsertColumn(1, "Função")

		atalhos = [
			("Ctrl+Alt+B", "Abrir Open Bible"),
			("Enter/Duplo clique", "Abrir item"),
			("Esc", "Voltar"),
			("Espaço", "Marcar/Desmarcar item"),
			("Ctrl+A", "Marcar todos os itens"),
			("Ctrl+Z", "Limpar seleção/marcas"),
			("Ctrl+C", "Copiar item(s)"),
			("Ctrl+E", "Abrir editor (somente leitura)"),
			("Ctrl+I", "Índice de livros"),
			("Ctrl+L", "Iniciar/Parar leitura contínua"),
			("Esquerda/Direita", "Capítulo anterior/próximo"),
			("Ctrl+Shift+C", "Comparar versículo entre versões"),
			("PageUp/PageDown", "Paginação busca/favoritos"),
			("Ctrl+P", "Buscar na Bíblia"),
			("Ctrl+R", "Ir para referência"),
			("Ctrl+N", "Adicionar nota"),
			("Ctrl+Del", "Remover nota"),
			("Ctrl+F", "Adicionar favorito"),
			("Ctrl+Shift+F", "Abrir favoritos"),
			("Ctrl+M", "Marcar capítulo como lido"),
			("Ctrl+Shift+M", "Listar capítulos lidos"),
			("Ctrl+Shift+P", "Plano de leitura da Bíblia em 1 ano"),
			("Ctrl+G", "Gerenciar Bíblias"),
			("Ctrl+B", "Backup e Restauração"),
			("Ctrl+D", "Devocional do dia (Rádio Maior Amor)"),
			("Ctrl+T", "Alternar versão"),
			("Ctrl++", "Aumentar fonte"),
			("Ctrl+-", "Diminuir fonte"),
			("F1", "Abrir esta ajuda rápida"),
			("F5", "Ir para capítulo ou versículo por número"),
		]

		for i, (a, f) in enumerate(atalhos):
			idx = lc.InsertItem(i, a)
			lc.SetItem(idx, 1, f)

		lc.SetColumnWidth(0, 240)
		lc.SetColumnWidth(1, 580)
		vbox.Add(lc, 1, wx.EXPAND | wx.ALL, 8)

		btnClose = wx.Button(dlg, wx.ID_CLOSE, "Fechar")
		vbox.Add(btnClose, 0, wx.ALIGN_RIGHT | wx.ALL, 8)

		dlg.SetSizerAndFit(vbox)
		dlg.CenterOnParent()
		self._bind_global_shortcuts_to_dialog(dlg)
		btnClose.Bind(wx.EVT_BUTTON, lambda e: dlg.Close())

		try:
			if lc.GetItemCount() > 0:
				lc.Focus(0)
				lc.Select(0)
		except Exception:
			pass

		dlg.ShowModal()
		dlg.Destroy()

		try:
			if self.nivel in ("livros", "capitulos", "versiculos", "busca", "favoritos", "plano", "planoDia") and self.lista:
				self.lista.SetFocus()
			else:
				self.txtLeitura.SetFocus()
		except Exception:
			pass

	def _confirmarFechamento(self):
		try:
			if self.configManager.get_skip_exit_prompt():
				return True
			dlg = wx.Dialog(self, title="Confirmar fechamento", style=wx.DEFAULT_DIALOG_STYLE)
			vbox = wx.BoxSizer(wx.VERTICAL)
			msg = wx.StaticText(dlg, label="Deseja fechar o Open Bible?")
			vbox.Add(msg, 0, wx.ALL, 10)
			chk = wx.CheckBox(dlg, label="Não lembrar novamente")
			vbox.Add(chk, 0, wx.ALL, 10)
			hbox = wx.BoxSizer(wx.HORIZONTAL)
			btnYes = wx.Button(dlg, wx.ID_YES, "Sim")
			btnNo = wx.Button(dlg, wx.ID_NO, "Não")
			btnYes.SetDefault()
			hbox.Add(btnYes, 0, wx.ALL, 5)
			hbox.Add(btnNo, 0, wx.ALL, 5)
			vbox.Add(hbox, 0, wx.ALIGN_RIGHT | wx.ALL, 5)
			dlg.SetSizerAndFit(vbox)
			self._bind_global_shortcuts_to_dialog(dlg)

			def _onYes(e): dlg.EndModal(wx.ID_YES)
			def _onNo(e): dlg.EndModal(wx.ID_NO)
			btnYes.Bind(wx.EVT_BUTTON, _onYes)
			btnNo.Bind(wx.EVT_BUTTON, _onNo)

			res = dlg.ShowModal()
			naoLembrar = chk.GetValue()
			dlg.Destroy()
			if naoLembrar:
				self.configManager.set_skip_exit_prompt(True)
			return res == wx.ID_YES
		except Exception:
			return True

	def _onCloseSaveLastPosition(self, event):
		try:
			if not self._confirmarFechamento():
				event.Veto()
				return
		except Exception:
			pass
		try:
			self._pararLeituraSeAtiva()
			for t in (getattr(self, '_txtUpdateTimer', None), getattr(self, '_savePositionTimer', None)):
				try:
					if t and t.IsRunning():
						t.Stop()
				except Exception:
					pass
			livro = self.livroAtual or getattr(self, "_lastVisitedBook", None)
			capitulo = self.capituloAtual or getattr(self, "_lastVisitedChapter", None)
			if livro and capitulo:
				self.configManager.set_last_position(self.versaoAtual, livro, capitulo)
		except Exception:
			pass
		event.Skip()

	def _bind_global_shortcuts_to_dialog(self, dlg):
		def _dialogCharHook(evt):
			keyCode = evt.GetKeyCode()
			ctrl = evt.ControlDown()
			shift = evt.ShiftDown()
			alt = evt.AltDown()

			if ctrl and not shift and not alt and keyCode == ord('F'):
				try:
					self._push_navigation_state()
					self.mostrarFavoritos()
				finally:
					try:
						dlg.EndModal(wx.ID_CANCEL)
					except Exception:
						dlg.Close()
				return
			if ctrl and not shift and not alt and keyCode == ord('I'):
				try:
					self.mostrarLivros()
				finally:
					try:
						dlg.EndModal(wx.ID_CANCEL)
					except Exception:
						dlg.Close()
				return
			if keyCode == wx.WXK_F1:
				try:
					self.mostrarAjudaRapida()
				except Exception:
					pass
				return
			if keyCode == wx.WXK_ESCAPE:
				try:
					dlg.EndModal(wx.ID_CANCEL)
				except Exception:
					dlg.Close()
				return
			evt.Skip()
		try:
			dlg.Bind(wx.EVT_CHAR_HOOK, _dialogCharHook)
		except Exception:
			pass

	def _promptContinuarLeituraSeExistir(self):
		try:
			if not self.versaoAtual:
				self.mostrarLivros()
				return
			livro, capitulo = self.configManager.get_last_position(self.versaoAtual)
			if self.configManager.get_skip_continue_prompt():
				self.mostrarLivros()
				if not livro or not capitulo:
					self._sequenciaBoasVindasSeNecessario()
				return

			if livro and capitulo:
				self._precisaBoasVindas = False

				nomeLivro = NOMES_LIVROS.get(livro, livro)
				dlg = wx.Dialog(self, title="Continuar leitura", style=wx.DEFAULT_DIALOG_STYLE)
				vbox = wx.BoxSizer(wx.VERTICAL)
				msg = wx.StaticText(dlg, label=f"Deseja continuar a leitura em '{nomeLivro}' - 'Capítulo {capitulo}'?")
				vbox.Add(msg, 0, wx.ALL, 10)
				chk = wx.CheckBox(dlg, label="Não mostrar novamente")
				vbox.Add(chk, 0, wx.ALL, 10)
				hbox = wx.BoxSizer(wx.HORIZONTAL)
				btnYes = wx.Button(dlg, wx.ID_YES, "Sim")
				btnNo = wx.Button(dlg, wx.ID_NO, "Não")
				btnYes.SetDefault()
				hbox.Add(btnYes, 0, wx.ALL, 5)
				hbox.Add(btnNo, 0, wx.ALL, 5)
				vbox.Add(hbox, 0, wx.ALIGN_RIGHT | wx.ALL, 5)
				dlg.SetSizerAndFit(vbox)
				dlg.CenterOnParent()
				self._bind_global_shortcuts_to_dialog(dlg)
				def _onYes(e): dlg.EndModal(wx.ID_YES)
				def _onNo(e): dlg.EndModal(wx.ID_NO)
				btnYes.Bind(wx.EVT_BUTTON, _onYes)
				btnNo.Bind(wx.EVT_BUTTON, _onNo)

				res = dlg.ShowModal()
				naoMostrar = chk.GetValue()
				dlg.Destroy()
				if naoMostrar:
					self.configManager.set_skip_continue_prompt(True)
				if res == wx.ID_YES:
					self._ultimoLivroSelecionado = livro
					self._ultimoCapituloSelecionado = capitulo
					self.mostrarVersiculos(livro, capitulo)
					try:
						if self._versosLista:
							self.lista.SetSelection(0)
							self.lista.SetFocus()
						self.leituraIndice = 0
					except Exception:
						pass
					self.anunciar(f"Continuando em {nomeLivro}, capítulo {capitulo}")
				else:
					self.mostrarLivros()
			else:
				self.mostrarLivros()
				self._sequenciaBoasVindasSeNecessario()
		except Exception:
			self.mostrarLivros()
			self._sequenciaBoasVindasSeNecessario()

	def _push_navigation_state(self):
		state = {
			"nivel": self.nivel,
			"livro": self.livroAtual,
			"capitulo": self.capituloAtual,
			"versao": self.versaoAtual,
			"selecao_index": self.lista.GetSelection(),
			"resultadosBusca": self.resultadosBusca if self.nivel == "busca" else None,
			"paginaAtual": self.paginaAtual if self.nivel == "busca" else None,
			"ultimoContextoBusca": self.ultimoContextoBusca,
			"plano_dia": getattr(self, "planoDiaAtual", None)
		}
		self._navigationStack.append(state)

	def _restore_navigation_state(self):
		if not self._navigationStack:
			return False

		state = self._navigationStack.pop()
		nivel = state.get("nivel")

		if nivel == "versiculos":
			self.mostrarVersiculos(state["livro"], state["capitulo"])
			try:
				if state["selecao_index"] != wx.NOT_FOUND:
					self.lista.SetSelection(state["selecao_index"])
					wx.CallAfter(self._ensureListFocus)
			except Exception:
				pass
			return True

		if nivel == "livros":
			self.mostrarLivros()
			try:
				if state["selecao_index"] != wx.NOT_FOUND:
					self.lista.SetSelection(state["selecao_index"])
					wx.CallAfter(self._ensureListFocus)
			except Exception:
				pass
			return True

		if nivel == "capitulos":
			self.mostrarCapitulos(state["livro"])
			try:
				if state["selecao_index"] != wx.NOT_FOUND:
					self.lista.SetSelection(state["selecao_index"])
					wx.CallAfter(self._ensureListFocus)
			except Exception:
				pass
			return True

		if nivel == "busca":
			self.resultadosBusca = state.get("resultadosBusca", [])
			self.paginaAtual = state.get("paginaAtual", 0)
			self.ultimoContextoBusca = state.get("ultimoContextoBusca")
			self.mostrarResultadosBusca()
			try:
				if state["selecao_index"] != wx.NOT_FOUND:
					self.lista.SetSelection(state["selecao_index"])
					wx.CallAfter(self._ensureListFocus)
			except Exception:
				pass
			return True

		if nivel == "lidos":
			self.mostrarCapitulosLidos()
			try:
				if state["selecao_index"] != wx.NOT_FOUND:
					self.lista.SetSelection(state["selecao_index"])
					wx.CallAfter(self._ensureListFocus)
			except Exception:
				pass
			return True

		if nivel == "favoritos":
			self.mostrarFavoritos()
			try:
				if state["selecao_index"] != wx.NOT_FOUND:
					self.lista.SetSelection(state["selecao_index"])
					wx.CallAfter(self._ensureListFocus)
			except Exception:
				pass
			return True

		if nivel in ("plano", "planoDia"):
			self.mostrarPlano(state.get("plano_dia") or self.planoDiaAtual or self.planManager.get_dia_atual())
			try:
				if state["selecao_index"] != wx.NOT_FOUND:
					self.lista.SetSelection(state["selecao_index"])
					wx.CallAfter(self._ensureListFocus)
			except Exception:
				pass
			return True

		return False

	def _updateVisibleButtons(self, visible_buttons):
		all_buttons = [
			self.btnLivroAnterior, self.btnAnterior, self.btnMarcarLido, self.btnProximo, self.btnProximoLivro,
			self.btnCopiar, self.btnAdicionarNota, self.btnRemoverNota, self.btnBuscar,
			self.btnFavoritos, self.btnPagAnterior, self.btnPagProxima,
			self.btnLimparBusca, self.btnIrParaDiaPlano, self.btnStatusPlano,
			self.btnContinuarPlano
		]

		visible_set = set(visible_buttons)

		for btn in all_buttons:
			btn.Hide()

		for btn in visible_buttons:
			btn.Show()

		# Esconde a caixa (moldura + título) inteira quando nenhum botão
		# dela estiver visível, em vez de deixar uma moldura vazia.
		for box, boxSizer, botoes in getattr(self, "_gruposBotoes", []):
			grupo_tem_botao_visivel = any(b in visible_set for b in botoes)
			self.btnSizer.Show(boxSizer, show=grupo_tem_botao_visivel, recursive=True)

		# Mostrar a caixa com recursive=True reexibe TODOS os botões dela,
		# inclusive os que acabaram de ser escondidos. Aqui cada botão volta
		# ao estado certo depois de as caixas serem ajustadas.
		for btn in all_buttons:
			btn.Show(btn in visible_set)

		self.btnSizer.Layout()

	def mostrarLivros(self, announce=True):
		self._pararLeituraSeAtiva()
		self._leituraDoPlano = False
		self._navigationStack.clear()
		self.nivel = "livros"
		self._trocarLista(usarListBox=False)
		self.livroAtual = None
		self.capituloAtual = None
		self._limparSelecao()
		self._resetMarksForLevel()
		livros_siglas = [sigla for sigla in NOMES_LIVROS if self.bibleManager.bible_tree.get(sigla)]
		self.livrosSiglas = livros_siglas
		nomes = [NOMES_LIVROS[s] for s in livros_siglas]
		self.lista.Freeze()
		self.lista.Clear()
		if nomes:
			self.lista.AppendItems(nomes)
		self.lista.Thaw()
		if nomes:
			if self._ultimoLivroSelecionado and self._ultimoLivroSelecionado in livros_siglas:
				try:
					idx = livros_siglas.index(self._ultimoLivroSelecionado)
					self.lista.SetSelection(idx)
				except Exception:
					self.lista.SetSelection(0)
			else:
				self.lista.SetSelection(0)
		else:
			self.lista.SetSelection(wx.NOT_FOUND)
		self._updateButtonsForLevel()
		try:
			self.btnCopiar.Disable()
		except Exception:
			pass
		self.SetTitle("Open Bible" + (f" – {self.versaoAtual}" if self.versaoAtual else ""))
		self._atualizarContexto(livro=None, capitulo=None)
		wx.CallAfter(self._ensureListFocus)
		self.leituraIndice = 0
		self._leituraTotalVersos = 0

		self.txtLeitura.SetValue("")

		if announce:
			if getattr(self, "_primeira_exibicao", True):
				# Na primeira abertura, o NVDA já lê o título da janela.
				# Não anunciamos nada aqui — _sequenciaBoasVindasSeNecessario
				# cuida de dizer "Selecione um livro" após o foco estabilizar.
				self._primeira_exibicao = False
			else:
				pass  # NVDA anuncia o foco na lista automaticamente

	def mostrarCapitulos(self, livro):
		self._pararLeituraSeAtiva()
		self._leituraDoPlano = False
		self.nivel = "capitulos"
		self._trocarLista(usarListBox=True)
		self._limparSelecao()
		self._resetMarksForLevel()
		self.livroAtual = livro
		caps_data = self.bibleManager.bible_tree.get(livro, {})
		caps = sorted(caps_data.keys())
		self.capitulos = caps
		self.lista.Freeze()
		self.lista.Clear()
		if caps:
			self.lista.AppendItems([str(c) for c in caps])
		self.lista.Thaw()
		if caps:
			if self._ultimoCapituloSelecionado and self._ultimoCapituloSelecionado in caps:
				try:
					idx = caps.index(self._ultimoCapituloSelecionado)
					self.lista.SetSelection(idx)
				except Exception:
					self.lista.SetSelection(0)
			else:
				self.lista.SetSelection(0)
		else:
			self.lista.SetSelection(wx.NOT_FOUND)
		self._updateButtonsForLevel()
		nomeLivro = NOMES_LIVROS.get(livro, livro)
		self.SetTitle("Open Bible" + (f" – {self.versaoAtual}" if self.versaoAtual else "") + f" – {nomeLivro}")
		self._atualizarContexto(livro=livro, capitulo=None)
		wx.CallAfter(self._ensureListFocus)
		self.leituraIndice = 0
		self._leituraTotalVersos = 0
		self.txtLeitura.SetValue(f"{nomeLivro}\nSelecione um capítulo.")
		self.anunciar("Selecione um capítulo")

	def _marcadorSelecao(self, versoNum):
		return f"✓{versoNum}"

	def _formatVersoLine(self, v, marcado=False):
		mostrar = self.configManager.get_mostrar_numeros_versiculos()
		if marcado:
			marca = self._marcadorSelecao(v['versiculo']) if mostrar else "✓"
			prefixoSel = marca + " "
		else:
			prefixoSel = ""
		if mostrar:
			return f"{prefixoSel}{v['versiculo']}: {v['texto']}"
		return f"{prefixoSel}{v['texto']}"

	def _renderLeituraCapitulo(self, livro, capitulo, linhas_versos, notasCap):
		try:
			self.txtLeitura.Freeze()
			self.txtLeitura.Clear()

			fonteBase = self.txtLeitura.GetFont()
			corTexto = self.txtLeitura.GetForegroundColour()
			corTitulo = self.lblContexto.GetForegroundColour()

			fonteTitulo = wx.Font(fonteBase)
			fonteTitulo.SetWeight(wx.FONTWEIGHT_BOLD)
			fonteTitulo.SetPointSize(fonteBase.GetPointSize() + 2)
			estiloTitulo = wx.TextAttr(corTitulo)
			estiloTitulo.SetFont(fonteTitulo)

			fonteNumero = wx.Font(fonteBase)
			fonteNumero.SetWeight(wx.FONTWEIGHT_BOLD)
			estiloNumero = wx.TextAttr(corTexto)
			estiloNumero.SetFont(fonteNumero)

			estiloNormal = wx.TextAttr(corTexto)
			estiloNormal.SetFont(fonteBase)

			self.txtLeitura.SetDefaultStyle(estiloTitulo)
			self.txtLeitura.AppendText(NOMES_LIVROS.get(livro, livro) + f" {capitulo}\n\n")

			for linha in linhas_versos:
				# A linha vem do _formatVersoLine. Com o número ligado, ela
				# começa por "12: texto" (ou "✓12: texto" se marcada); com o
				# número desligado, vem só o texto. Só tratamos o começo como
				# número se ele for mesmo um número de versículo, senão um
				# texto que contenha ":" seria cortado por engano.
				prefixo = resto = None
				if ": " in linha:
					possivel, r = linha.split(": ", 1)
					if re.match(r"^\s*✓?\s*\d+\s*$", possivel):
						prefixo, resto = possivel, r
				if prefixo is not None:
					self.txtLeitura.SetDefaultStyle(estiloNumero)
					self.txtLeitura.AppendText(prefixo + ": ")
					self.txtLeitura.SetDefaultStyle(estiloNormal)
					# Linha em branco extra entre versículos = mais espaçamento,
					# facilita achar onde um versículo termina e outro começa.
					self.txtLeitura.AppendText(resto + "\n\n")
				else:
					self.txtLeitura.SetDefaultStyle(estiloNormal)
					self.txtLeitura.AppendText(linha + "\n\n")

			if notasCap:
				self.txtLeitura.SetDefaultStyle(estiloNormal)
				self.txtLeitura.AppendText("\n---- Anotações ----\n")
				for n in notasCap:
					if "versiculo" in n:
						self.txtLeitura.AppendText(f"Nota {n['versiculo']}: {n['nota']}\n")
					else:
						self.txtLeitura.AppendText(f"Nota capítulo {capitulo}: {n['nota']}\n")

			# As várias chamadas de AppendText/SetDefaultStyle em sequência
			# podem deixar um trecho "selecionado" residualmente, que
			# aparece como uma caixa cinza-clara de fundo (seleção inativa
			# do Windows) atrás dos primeiros versículos. Limpa isso.
			self.txtLeitura.SetSelection(0, 0)
			self.txtLeitura.ShowPosition(0)
		finally:
			try:
				self.txtLeitura.Thaw()
			except Exception:
				pass

	def toggleMarcarCapituloLido(self):
		if self.nivel != "versiculos" or not self.livroAtual or not self.capituloAtual:
			self.anunciar("Abra um capítulo para marcar como lido.")
			return

		is_read = self.readManager.is_read(self.livroAtual, self.capituloAtual)
		if is_read:
			self.readManager.remove(self.livroAtual, self.capituloAtual)
			self.btnMarcarLido.SetLabel("Marcar capítulo como lido")
			self.anunciar("Capítulo desmarcado como lido")
		else:
			self.readManager.mark_read(self.livroAtual, self.capituloAtual)
			self.btnMarcarLido.SetLabel("Desmarcar capítulo como lido")
			self.anunciar("Capítulo marcado como lido")

	def mostrarVersiculos(self, livro, capitulo):
		self._pararLeituraSeAtiva()
		self.nivel = "versiculos"
		self._trocarLista(usarListBox=True)
		self._resetMarksForLevel()
		self.livroAtual = livro
		self.capituloAtual = capitulo

		# Leitura do plano: só abrir o capítulo NÃO marca ele como
		# lido. O capítulo só conta como lido quando o leitor
		# termina ele: apertando "Próximo" para avançar
		# (_proximoCapituloPlano) ou confirmando no diálogo de
		# conclusão do dia (_dialogoConcluirDiaPlano). Antes, abrir
		# já marcava — e só navegar pelos capítulos marcava dias
		# inteiros como concluídos sem o leitor ter lido nada.

		try:
			self._lastVisitedBook = livro
			self._lastVisitedChapter = capitulo
			if self._savePositionTimer.IsRunning():
				self._savePositionTimer.Stop()
			self._savePositionTimer.Start(800, oneShot=True)
		except Exception:
			pass

		is_read = self.readManager.is_read(livro, capitulo)
		self.btnMarcarLido.SetLabel("Desmarcar capítulo como lido" if is_read else "Marcar capítulo como lido")

		caps_data = self.bibleManager.bible_tree.get(livro, {})
		self.capitulos = sorted(caps_data.keys())

		versos = caps_data.get(capitulo, [])
		self._versosSelecionados = [v for v in self._versosSelecionados if v in versos]

		linhas = [self._formatVersoLine(v, any(s is v for s in self._versosSelecionados)) for v in versos]

		notasCap = [n for n in self.indexNotasPorLivro.get(livro, []) if n["capitulo"] == capitulo]

		self._versosLista = versos
		self._notasLista = notasCap
		self._temHeaderNotas = bool(notasCap)
		self._leituraTotalVersos = len(self._versosLista)

		self.lista.Freeze()
		self.lista.Clear()
		if linhas:
			self.lista.AppendItems(linhas)
		if notasCap:
			self.lista.Append("---- Anotações ----")
			for n in notasCap:
				if "versiculo" in n:
					linha = f"Nota {n['versiculo']}: {n['nota']}"
				else:
					linha = f"Nota capítulo {capitulo}: {n['nota']}"
				self.lista.Append(linha)
		self.lista.Thaw()

		if linhas:
			self.lista.SetSelection(0)
			self.lista.SetFocus()
		else:
			self.lista.SetSelection(wx.NOT_FOUND)

		nomeLivro = NOMES_LIVROS.get(livro, livro)
		self.SetTitle("Open Bible" + (f" – {self.versaoAtual}" if self.versaoAtual else "") + f" – {nomeLivro} {capitulo}")
		self._updateButtonsForChapter()
		wx.CallAfter(self._ensureListFocus)
		self._atualizarContexto(livro=livro, capitulo=capitulo)

		self._renderLeituraCapitulo(livro, capitulo, linhas, notasCap)

		self.leituraIndice = 0
		self.anunciar(f"{nomeLivro}, capítulo {capitulo}")

	def abrir(self):
		idx = self.lista.GetSelection()
		if idx == wx.NOT_FOUND:
			return

		if self.nivel == "livros":
			livro = self.livrosSiglas[idx]
			self._ultimoLivroSelecionado = livro
			self._ultimoCapituloSelecionado = None
			self.mostrarCapitulos(livro)
			return

		if self.nivel == "capitulos":
			# Pega o número pela lista de capítulos, não pelo texto da tela:
			# um capítulo marcado com Espaço aparece como "✓ 3", e converter
			# esse texto em número dava erro — o Enter não abria nada.
			if not (0 <= idx < len(self.capitulos)):
				return
			cap = self.capitulos[idx]
			self._ultimoCapituloSelecionado = cap
			self.mostrarVersiculos(self.livroAtual, cap)
			return

		if self.nivel == "versiculos":
			numVersos = len(self._versosLista)
			if idx < numVersos:
				texto = self.lista.GetString(idx)
				self.anunciar(texto)
				return

			if self._temHeaderNotas and idx == numVersos:
				self.anunciar("Anotações")
				return

			notaIndexBase = numVersos + (1 if self._temHeaderNotas else 0)
			notaIdx = idx - notaIndexBase
			if 0 <= notaIdx < len(self._notasLista):
				nota = self._notasLista[notaIdx]
				if "versiculo" in nota:
					versoNum = int(nota["versiculo"])
					try:
						pos = [v["versiculo"] for v in self._versosLista].index(versoNum)
						self.lista.SetSelection(pos)
						self.lista.SetFocus()
						texto = self.lista.GetString(pos)
						self.anunciar(texto)
					except Exception:
						msgNota = f"Nota {versoNum}: {nota['nota']}"
						self.anunciar(msgNota)
				else:
					msgNota = f"Nota capítulo {self.capituloAtual}: {nota['nota']}"
					self.anunciar(msgNota)
				return

			texto = self.lista.GetString(idx)
			self.anunciar(texto)
			return

		if self.nivel == "busca":
			inicio = self.paginaAtual * self.itensPorPagina
			v = self.resultadosBusca[inicio + idx]
			self._ultimoLivroSelecionado = v["livro"]
			self._ultimoCapituloSelecionado = v["capitulo"]
			self._navigationStack = [s for s in self._navigationStack if s["nivel"] != "busca"]
			self.mostrarVersiculos(v["livro"], v["capitulo"])
			try:
				versos_cap = self.bibleManager.bible_tree[v["livro"]][v["capitulo"]]
				pos = [vv["versiculo"] for vv in versos_cap].index(v["versiculo"])
				self.lista.SetSelection(pos)
				self.lista.SetFocus()
				nomeLivro = NOMES_LIVROS.get(v["livro"], v["livro"])
				self.anunciar(f"{nomeLivro}, capítulo {v['capitulo']}")
				versoLinha = f"{v['versiculo']}: {v['texto']}"
				self.anunciar(versoLinha)
			except Exception:
				pass
			self.ultimoContextoBusca = {
				"resultados": self.resultadosBusca,
				"pagina": self.paginaAtual,
				"termo": getattr(self, "_ultimoTermoBusca", None),
				"filtroLivro": getattr(self, "_ultimoFiltroLivro", None),
			}
			return

		if self.nivel == "favoritos":
			inicio = self.favPaginaAtual * self.favItensPorPagina
			realIdx = inicio + idx
			if 0 <= realIdx < len(self.favoritos):
				fav = self.favoritos[realIdx]
				self._ultimoLivroSelecionado = fav["livro"]
				self._ultimoCapituloSelecionado = fav["capitulo"]
				self._navigationStack = [s for s in self._navigationStack if s["nivel"] != "favoritos"]
				self.mostrarVersiculos(fav["livro"], fav["capitulo"])
				try:
					versos_cap = self.bibleManager.bible_tree[fav["livro"]][fav["capitulo"]]
					pos = [vv["versiculo"] for vv in versos_cap].index(fav["versiculo"])
					self.lista.SetSelection(pos)
					self.lista.SetFocus()
					nomeLivro = NOMES_LIVROS.get(fav["livro"], fav["livro"])
					self.anunciar(f"{nomeLivro}, capítulo {fav['capitulo']}")
					versoLinha = f"{fav['versiculo']}: {fav['texto']}"
					self.anunciar(versoLinha)
				except Exception:
					pass
			return

		if self.nivel == "lidos":
			inicio = self.lidosPaginaAtual * self.lidosItensPorPagina
			realIdx = inicio + idx
			if 0 <= realIdx < len(self.lidosLista):
				item = self.lidosLista[realIdx]
				self._ultimoLivroSelecionado = item["livro"]
				self._ultimoCapituloSelecionado = item["capitulo"]
				self._push_navigation_state()
				self.mostrarVersiculos(item["livro"], item["capitulo"])
			return

		if self.nivel == "plano":
			# Enter numa leitura do dia abre o capítulo. O dia já
			# está aberto na mesma tela — o popup escolhe o dia,
			# sem Enter.
			if 0 <= idx < len(self.planoLeituras):
				sigla, cap = self.planoLeituras[idx]
				caps_livro = self.bibleManager.bible_tree.get(sigla)
				if not caps_livro:
					wx.MessageBox(f"O livro de {NOMES_LIVROS.get(sigla, sigla)} não está disponível nesta versão da Bíblia.", "Indisponível", wx.OK | wx.ICON_WARNING)
					return
				if cap not in caps_livro:
					wx.MessageBox(f"Capítulo {cap} não encontrado em {NOMES_LIVROS.get(sigla, sigla)}.", "Erro", wx.OK | wx.ICON_ERROR)
					return
				self._ultimoLivroSelecionado = sigla
				self._ultimoCapituloSelecionado = cap
				self._leituraDoPlano = True
				self._push_navigation_state()
				self.mostrarVersiculos(sigla, cap)
			return

	def abrirEditorTexto(self):
		self._pararLeituraSeAtiva()
		idx = self.lista.GetSelection()
		if idx == wx.NOT_FOUND:
			return

		texto_exibir = ""
		titulo = "Editor de Versículo"

		if self.nivel == "versiculos":
			if idx < len(self._versosLista):
				v = self._versosLista[idx]
				livroNome = NOMES_LIVROS.get(self.livroAtual, self.livroAtual)
				titulo = f"{livroNome} {self.capituloAtual}:{v['versiculo']}"
				texto_exibir = v['texto']
			else:
				return
		elif self.nivel == "busca":
			inicio = self.paginaAtual * self.itensPorPagina
			realIdx = inicio + idx
			if 0 <= realIdx < len(self.resultadosBusca):
				v = self.resultadosBusca[realIdx]
				livroNome = NOMES_LIVROS.get(v['livro'], v['livro'])
				titulo = f"{livroNome} {v['capitulo']}:{v['versiculo']}"
				texto_exibir = v['texto']
			else:
				return
		elif self.nivel == "favoritos":
			inicio = self.favPaginaAtual * self.favItensPorPagina
			realIdx = inicio + idx
			if 0 <= realIdx < len(self.favoritos):
				fav = self.favoritos[realIdx]
				livroNome = NOMES_LIVROS.get(fav["livro"], fav["livro"])
				titulo = f"{livroNome} {fav['capitulo']}:{fav['versiculo']}"
				texto_exibir = fav['texto']
			else:
				return
		else:
			return

		dlg = wx.Dialog(self, title=titulo, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		vbox = wx.BoxSizer(wx.VERTICAL)

		txtEditor = wx.TextCtrl(dlg, value=texto_exibir, style=wx.TE_MULTILINE | wx.TE_READONLY, name="Texto do versículo")
		try:
			f = txtEditor.GetFont()
			f.SetPointSize(16)
			txtEditor.SetFont(f)
		except Exception:
			pass

		vbox.Add(txtEditor, 1, wx.EXPAND | wx.ALL, 10)

		btnFechar = wx.Button(dlg, wx.ID_CLOSE, "Fechar")
		vbox.Add(btnFechar, 0, wx.ALIGN_RIGHT | wx.ALL, 10)

		dlg.SetSizer(vbox)
		dlg.SetSize((600, 400))
		dlg.CenterOnParent()

		btnFechar.Bind(wx.EVT_BUTTON, lambda e: dlg.Close())

		def _onEditorChar(evt):
			if evt.GetKeyCode() == wx.WXK_ESCAPE:
				dlg.Close()
			else:
				evt.Skip()
		txtEditor.Bind(wx.EVT_CHAR_HOOK, _onEditorChar)

		dlg.ShowModal()
		dlg.Destroy()
		self.lista.SetFocus()

	def _bip(self):
		"""Emite um bip curto via NVDA para sinalizar limite de navegação."""
		try:
			import tones
			tones.beep(440, 40)
		except Exception:
			pass

	def _bipDiscreto(self):
		"""Bip mais suave, usado só como sinalização passageira (ex: ao
		passar por um capítulo já lido) — não deve chamar tanta atenção
		quanto o bip de aviso de fechamento do programa."""
		try:
			import tones
			tones.beep(880, 15)
		except Exception:
			pass

	def voltar(self):
		self._pararLeituraSeAtiva()

		if self._restore_navigation_state():
			return

		if self.nivel == "versiculos":
			self._ultimoCapituloSelecionado = self.capituloAtual
			self.mostrarCapitulos(self.livroAtual)
		elif self.nivel == "capitulos":
			self._ultimoLivroSelecionado = self.livroAtual
			self.mostrarLivros()
			self._bip()  # avisa: próximo Escape fecha o programa
		elif self.nivel in ("busca", "favoritos", "lidos", "plano", "planoDia"):
			self.mostrarLivros()
			self._bip()  # avisa: próximo Escape fecha o programa
		else:
			self.Close()  # já está na lista de livros: fecha

	def _capituloAnteriorPlano(self):
		"""Botão "Capítulo anterior" dentro da leitura do plano:
		volta para o capítulo anterior do mesmo dia. No primeiro
		capítulo do dia, não faz nada."""
		dia = self.planoDiaAtual or self.planManager.dia_do_capitulo(self.livroAtual, self.capituloAtual)
		if not dia:
			return
		leituras = self.planManager.dia(dia)
		indice = None
		for i, (sigla, cap) in enumerate(leituras):
			if sigla == self.livroAtual and cap == self.capituloAtual:
				indice = i
				break
		if indice is None or indice == 0:
			return
		sigla, cap = leituras[indice - 1]
		self._abrirCapituloPlano(sigla, cap)

	def capituloAnterior(self):
		self._pararLeituraSeAtiva()
		if getattr(self, "_leituraDoPlano", False) and self.nivel == "versiculos":
			self._capituloAnteriorPlano()
			return
		if self.nivel == "versiculos" and self.capituloAtual is not None and self.capitulos:
			try:
				idx = self.capitulos.index(self.capituloAtual)
				if idx > 0:
					novoCap = self.capitulos[idx - 1]
					self._ultimoCapituloSelecionado = novoCap
					self.mostrarVersiculos(self.livroAtual, novoCap)
			except (ValueError, Exception):
				pass

	def proximoCapitulo(self):
		self._pararLeituraSeAtiva()
		if getattr(self, "_leituraDoPlano", False) and self.nivel == "versiculos":
			self._proximoCapituloPlano()
			return
		if self.nivel == "versiculos" and self.capituloAtual is not None and self.capitulos:
			try:
				idx = self.capitulos.index(self.capituloAtual)
				if idx < len(self.capitulos) - 1:
					novoCap = self.capitulos[idx + 1]
					self._ultimoCapituloSelecionado = novoCap
					self.mostrarVersiculos(self.livroAtual, novoCap)
			except (ValueError, Exception):
				pass

	def livroAnterior(self):
		self._pararLeituraSeAtiva()
		if self.nivel != "versiculos" or not self.livroAtual:
			return
		livrosSiglas = [s for s in NOMES_LIVROS if self.bibleManager.bible_tree.get(s)]
		try:
			idx = livrosSiglas.index(self.livroAtual)
			if idx > 0:
				novoLivro = livrosSiglas[idx - 1]
				caps = sorted(self.bibleManager.bible_tree[novoLivro].keys())
				ultimoCap = caps[-1]
				self._ultimoLivroSelecionado = novoLivro
				self._ultimoCapituloSelecionado = ultimoCap
				self.mostrarVersiculos(novoLivro, ultimoCap)
				nomeLivro = NOMES_LIVROS.get(novoLivro, novoLivro)
				self.anunciar(f"{nomeLivro}, capítulo {ultimoCap}")
		except (ValueError, Exception):
			pass

	def proximoLivro(self):
		self._pararLeituraSeAtiva()
		if self.nivel != "versiculos" or not self.livroAtual:
			return
		livrosSiglas = [s for s in NOMES_LIVROS if self.bibleManager.bible_tree.get(s)]
		try:
			idx = livrosSiglas.index(self.livroAtual)
			if idx < len(livrosSiglas) - 1:
				novoLivro = livrosSiglas[idx + 1]
				caps = sorted(self.bibleManager.bible_tree[novoLivro].keys())
				primeiroCap = caps[0]
				self._ultimoLivroSelecionado = novoLivro
				self._ultimoCapituloSelecionado = primeiroCap
				self.mostrarVersiculos(novoLivro, primeiroCap)
				nomeLivro = NOMES_LIVROS.get(novoLivro, novoLivro)
				self.anunciar(f"{nomeLivro}, capítulo {primeiroCap}")
		except (ValueError, Exception):
			pass

	def _calcIntervalo(self, texto: str) -> int:
		# Estima tempo de fala: ~13ms/char + 400ms de margem após o fim.
		# O delay começa DEPOIS de anunciar(), então precisa cobrir
		# o tempo de fala do NVDA mais uma pausa natural entre versículos.
		base = 400
		porChar = 13
		tempo = base + len(texto) * porChar
		return max(800, min(8000, tempo))

	def _toggleLeitura(self):
		if self.nivel != "versiculos":
			self.anunciar("Abra um capítulo para iniciar a leitura contínua")
			return
		if self.leituraAtiva:
			# Para o timer e cancela a fala imediatamente
			self._pararLeituraSeAtiva()
			try:
				import speech as _sp
				_sp.cancelSpeech()
			except Exception:
				pass
			# leituraIndice aponta para o verso que estava sendo lido —
			# guardamos para retomar exatamente nele
			wx.CallLater(150, lambda: self.anunciar("Leitura interrompida"))
		else:
			self._iniciarLeituraContinua()

	def _iniciarLeituraContinua(self):
		total_versos = self._leituraTotalVersos or len(self._versosLista)
		if total_versos <= 0:
			return

		# Se está retomando após pausa, leituraIndice já aponta para o verso
		# correto (foi preservado por _pararLeituraSeAtiva).
		# Se está iniciando do zero, usa a seleção atual da lista.
		sel = self.lista.GetSelection()
		if sel != wx.NOT_FOUND and sel < total_versos:
			# Só sobrescreve se o usuário moveu a seleção manualmente
			# (detectado porque leituraIndice != sel)
			if not self.leituraAtiva:
				self.leituraIndice = sel

		if self.leituraIndice >= total_versos:
			self.leituraIndice = 0

		self.leituraAtiva = True
		# Token de sessão: garante que CallLater residual de sessões
		# anteriores não interfira
		self._leituraToken = getattr(self, "_leituraToken", 0) + 1
		token_atual = self._leituraToken

		self.anunciar("Leitura contínua iniciada")
		wx.CallLater(700, lambda: self._falarECalcularProximo(token_atual))

	def _pararLeituraSeAtiva(self):
		try:
			if self.leituraTimer.IsRunning():
				self.leituraTimer.Stop()
		except Exception:
			pass
		self.leituraAtiva = False
		# Invalida qualquer CallLater pendente incrementando o token
		self._leituraToken = getattr(self, "_leituraToken", 0) + 1

	def _falarECalcularProximo(self, token=None):
		# Ignora chamadas de sessões anteriores (token inválido)
		if token is not None and token != getattr(self, "_leituraToken", None):
			return
		if not self.leituraAtiva:
			return

		total_versos = self._leituraTotalVersos or len(self._versosLista)
		if self.leituraIndice >= total_versos:
			self._pararLeituraSeAtiva()
			self.anunciar("Fim do capítulo")
			return

		try:
			self.lista.SetSelection(self.leituraIndice)
			self.lista.SetFocus()
			texto = self.lista.GetString(self.leituraIndice)
			self.anunciar(texto)

			tempoEspera = self._calcIntervalo(texto)
			self.leituraTimer.Start(tempoEspera, oneShot=True)

		except Exception:
			self._pararLeituraSeAtiva()

	def _onLeituraTick(self, event):
		if not self.leituraAtiva:
			self._pararLeituraSeAtiva()
			return

		# Incrementa DEPOIS de ter falado o verso atual (tick = "terminei este, vá pro próximo")
		self.leituraIndice += 1
		self._falarECalcularProximo(getattr(self, "_leituraToken", None))

	def _strip_prefix(self, s: str) -> str:
		return s.lstrip(" ✓")

	def _toggleMarkCurrentItem(self):
		if self.nivel == "livros":
			if ui:
				ui.message("Seleção não disponível no índice de livros.")
			return
		idx = self.lista.GetSelection()
		if idx == wx.NOT_FOUND:
			return

		if self.nivel == "versiculos":
			if idx < len(self._versosLista):
				v = self._versosLista[idx]
				marcado = any(s is v for s in self._versosSelecionados)
				if marcado:
					self._versosSelecionados = [s for s in self._versosSelecionados if s is not v]
					self.anunciar(f"Versículo {v['versiculo']} desmarcado")
				else:
					self._versosSelecionados.append(v)
					self.anunciar(f"Versículo {v['versiculo']} selecionado")
				try:
					self.lista.SetString(idx, self._formatVersoLine(v, not marcado))
				except Exception:
					pass
			return

		if idx in self._markedIndices:
			self._markedIndices.remove(idx)
			self.anunciar("Item desmarcado")
		else:
			self._markedIndices.add(idx)
			self.anunciar("Item marcado")
		self._refreshListWithMarks(incrementalIndex=idx)

	def _markAllCurrent(self):
		if self.nivel == "livros":
			if ui:
				ui.message("Seleção não disponível no índice de livros.")
			return
		if self.nivel == "versiculos":
			self._versosSelecionados = list(self._versosLista)
			try:
				for i, v in enumerate(self._versosLista):
					self.lista.SetString(i, self._formatVersoLine(v, True))
				self.lista.SetSelection(0)
				self.lista.SetFocus()
			except Exception:
				pass
			self.anunciar("Todos os versículos do capítulo selecionados")
			return
		count = self.lista.GetCount()
		self._markedIndices = set(range(count))
		self._refreshListWithMarks()
		self.anunciar("Todos os itens selecionados")

	def _clearMarks_global(self):
		if self.nivel == "livros":
			if ui:
				ui.message("Seleção não disponível no índice de livros.")
			return
		if self.nivel == "versiculos":
			try:
				for i, v in enumerate(self._versosLista):
					self.lista.SetString(i, self._formatVersoLine(v, False))
			except Exception:
				pass
			self._limparSelecao()
			self.anunciar("Seleção de versículos limpa")
			return
		self._markedIndices = set()
		self._refreshListWithMarks()
		self.anunciar("Seleção limpa")

	def _refreshListWithMarks(self, incrementalIndex=None):
		if self.nivel in ("busca", "favoritos", "capitulos"):
			try:
				self.lista.Freeze()
			except Exception:
				pass
			try:
				if incrementalIndex is not None:
					try:
						s = self._strip_prefix(self.lista.GetString(incrementalIndex))
						prefix = "✓ " if incrementalIndex in self._markedIndices else ""
						self.lista.SetString(incrementalIndex, f"{prefix}{s}")
					except Exception:
						pass
				else:
					try:
						count = self.lista.GetCount()
						for i in range(count):
							s = self._strip_prefix(self.lista.GetString(i))
							prefix = "✓ " if i in self._markedIndices else ""
							self.lista.SetString(i, f"{prefix}{s}")
					except Exception:
						pass
			finally:
				try:
					self.lista.Thaw()
				except Exception:
					pass

	def _copyTextAsync(self, textoCopiar: str, onDone=None):
		if self._clipboardInProgress:
			return

		textoSeg = textoCopiar if isinstance(textoCopiar, str) else str(textoCopiar)
		self._clipboardInProgress = True

		try:
			hwndOwner = self.GetHandle()
		except Exception:
			hwndOwner = 0

		def finalizar(ok: bool):
			self._clipboardInProgress = False
			try:
				if ok:
					if onDone:
						onDone()
				else:
					if ui:
						ui.message("Não foi possível acessar a área de transferência.")
			except Exception:
				pass

		def tentarWxClipboard():
			try:
				if wx.TheClipboard.Open():
					try:
						wx.TheClipboard.SetData(wx.TextDataObject(textoSeg))
						try:
							wx.TheClipboard.Flush()
						except Exception:
							pass
						wx.TheClipboard.Close()
						wx.CallLater(10, finalizar, True)
						return True
					except Exception:
						try:
							wx.TheClipboard.Close()
						except Exception:
							pass
			except Exception:
				pass
			return False

		def tentarWin32UmaVez():
			try:
				if win32clipboard and win32con:
					win32clipboard.OpenClipboard(hwndOwner)
					try:
						win32clipboard.EmptyClipboard()
						win32clipboard.SetClipboardData(win32con.CF_UNICODETEXT, textoSeg)
						win32clipboard.CloseClipboard()
						wx.CallLater(10, finalizar, True)
						return True
					except Exception:
						try:
							win32clipboard.CloseClipboard()
						except Exception:
							pass
			except Exception:
				pass
			return False

		def tentarWin32ComRetentativa(tentativa=0, maxTentativas=8):
			if tentarWin32UmaVez():
				return
			if tentativa < maxTentativas - 1:
				wx.CallLater(25, tentarWin32ComRetentativa, tentativa + 1, maxTentativas)
			else:
				wx.CallLater(10, finalizar, False)

		if tentarWxClipboard():
			return
		tentarWin32ComRetentativa()

	def _copyMarkedOrSelected(self):
		textoCopiar = ""
		ref = ""
		copiedCount = 0
		if self.nivel == "versiculos":
			idx = self.lista.GetSelection()
			def ref_str_interval_or_list(livroNome, cap, vers_list):
				vs = sorted(set(int(v) for v in vers_list))
				ranges = []
				start = None
				prev = None
				for num in vs:
					if start is None:
						start = num
						prev = num
					elif num == prev + 1:
						prev = num
					else:
						ranges.append((start, prev))
						start = num
						prev = num
				if start is not None:
					ranges.append((start, prev))
				parts = []
				for s, e in ranges:
					if s == e:
						parts.append(str(s))
					else:
						parts.append(f"{s}-{e}")
				return f"{livroNome} {cap}:{','.join(parts)}"
			if self._versosSelecionados:
				selecionados = sorted(self._versosSelecionados, key=lambda x: x["versiculo"])
				textos = [f"{v['texto']}" for v in selecionados]
				numeros = [v['versiculo'] for v in selecionados]
				livroNome = NOMES_LIVROS.get(self.livroAtual, self.livroAtual)
				ref = ref_str_interval_or_list(livroNome, self.capituloAtual, numeros)
				textoCopiar = "\n".join(textos) + "\n" + ref
				copiedCount = len(selecionados)
			else:
				if idx == wx.NOT_FOUND or idx >= len(self._versosLista):
					if ui:
						ui.message("Selecione um versículo para copiar")
					return
				v = self._versosSelecionados[0] if self._versosSelecionados else self._versosLista[idx]
				livroNome = NOMES_LIVROS.get(self.livroAtual, self.livroAtual)
				ref = f"{livroNome} {self.capituloAtual}:{v['versiculo']}"
				textoCopiar = f"{v['texto']} - {ref}"
				copiedCount = 1
		elif self.nivel == "busca":
			indices = list(self._markedIndices)
			if not indices:
				sel = self.lista.GetSelection()
				if sel != wx.NOT_FOUND:
					indices = [sel]
			inicio = self.paginaAtual * self.itensPorPagina
			linhas = []
			for i in indices:
				realIdx = inicio + i
				if 0 <= realIdx < len(self.resultadosBusca):
					v = self.resultadosBusca[realIdx]
					ref_line = f"{NOMES_LIVROS.get(v['livro'], v['livro'])} {v['capitulo']}:{v['versiculo']}"
					linhas.append(f"{v['texto']} - {ref_line}")
			if not linhas:
				if ui:
					ui.message("Nada para copiar.")
				return
			textoCopiar = "\n".join(linhas)
			copiedCount = len(linhas)
		elif self.nivel == "favoritos":
			indices = list(self._markedIndices)
			if not indices:
				sel = self.lista.GetSelection()
				if sel != wx.NOT_FOUND:
					indices = [sel]
			inicio = self.favPaginaAtual * self.favItensPorPagina
			linhas = []
			for i in indices:
				realIdx = inicio + i
				if 0 <= realIdx < len(self.favoritos):
					f = self.favoritos[realIdx]
					livroNome = NOMES_LIVROS.get(f["livro"], f["livro"])
					linhas.append(f"{f['texto']} - {livroNome} {f['capitulo']}:{f['versiculo']}")
			if not linhas:
				if ui:
					ui.message("Nada para copiar.")
				return
			textoCopiar = "\n".join(linhas)
			copiedCount = len(linhas)
		elif self.nivel == "capitulos":
			indices = list(self._markedIndices)
			if not indices:
				sel = self.lista.GetSelection()
				if sel != wx.NOT_FOUND:
					indices = [sel]
			linhas = []
			livroNome = NOMES_LIVROS.get(self.livroAtual, self.livroAtual or "")
			for i in indices:
				try:
					capStr = self._strip_prefix(self.lista.GetString(i)).strip()
					linhas.append(f"{livroNome} {capStr}")
				except Exception:
					pass
			if not linhas:
				if ui:
					ui.message("Nada para copiar.")
				return
			textoCopiar = "\n".join(linhas)
			copiedCount = len(linhas)
		else:
			if ui:
				ui.message("Copiar não disponível no índice de livros.")
			return

		def _done_msg():
			try:
				if self.nivel == "versiculos" and ref:
					ui.message(f"Copiado: {ref}")
				else:
					ui.message(f"Copiado {copiedCount} item(s).")
			except Exception:
				pass

		self._copyTextAsync(textoCopiar, onDone=_done_msg)

	def adicionarNota(self):
		if self.nivel != "versiculos":
			if ui:
				ui.message("Abra um capítulo para adicionar notas")
			return

		dlg = wx.Dialog(self, title="Adicionar Nota" + (f" – {self.versaoAtual}" if self.versaoAtual else ""))
		vbox = wx.BoxSizer(wx.VERTICAL)

		lblTexto = wx.StaticText(dlg, label="Digite sua anotação:")
		txtNota = wx.TextCtrl(dlg, style=wx.TE_MULTILINE, name="Texto da anotação")
		vbox.Add(lblTexto, 0, wx.ALL, 5)
		vbox.Add(txtNota, 1, wx.EXPAND | wx.ALL, 5)

		chkVersiculo = wx.CheckBox(dlg, label="Associar ao versículo selecionado")
		vbox.Add(chkVersiculo, 0, wx.ALL, 5)

		hbox = wx.BoxSizer(wx.HORIZONTAL)
		btnOK = wx.Button(dlg, wx.ID_OK, "Salvar")
		btnCancel = wx.Button(dlg, wx.ID_CANCEL, "Cancelar")
		hbox.Add(btnOK, 0, wx.ALL, 5)
		hbox.Add(btnCancel, 0, wx.ALL, 5)
		vbox.Add(hbox, 0, wx.ALIGN_RIGHT | wx.ALL, 5)

		dlg.SetSizerAndFit(vbox)
		self._bind_global_shortcuts_to_dialog(dlg)

		if dlg.ShowModal() == wx.ID_OK:
			notaTxt = txtNota.GetValue().strip()
			if notaTxt:
				novaNota = {
					"livro": self.livroAtual,
					"capitulo": self.capituloAtual,
					"nota": notaTxt
				}
				if chkVersiculo.GetValue():
					idx = self.lista.GetSelection()
					if idx != wx.NOT_FOUND and idx < len(self._versosLista):
						novaNota["versiculo"] = self._versosLista[idx]["versiculo"]

				self.notesManager.add(novaNota)
				self.notas.append(novaNota)
				self.indexNotasPorLivro[self.livroAtual].append(novaNota)
				try:
					if not self._temHeaderNotas:
						self.lista.Append("---- Anotações ----")
						self._temHeaderNotas = True
					self.lista.Append(
						f"Nota {novaNota.get('versiculo', 'capítulo ' + str(self.capituloAtual))}: {novaNota['nota']}"
					)
					self._notasLista.append(novaNota)
					self._renderLeituraCapitulo(self.livroAtual, self.capituloAtual,
						[self._formatVersoLine(v, any(s is v for s in self._versosSelecionados)) for v in self._versosLista],
						self._notasLista)
				except Exception:
					self.mostrarVersiculos(self.livroAtual, self.capituloAtual)
		dlg.Destroy()

	def removerNota(self):
		if self.nivel != "versiculos":
			if ui:
				ui.message("Abra um capítulo para remover notas")
			return

		idx = self.lista.GetSelection()
		if idx == wx.NOT_FOUND:
			return

		numVersos = len(self._versosLista)
		notaIndexBase = numVersos + (1 if self._temHeaderNotas else 0)
		notaIdx = idx - notaIndexBase

		if notaIdx < 0 or notaIdx >= len(self._notasLista):
			if ui:
				ui.message("Selecione uma nota para remover")
			return

		nota = self._notasLista[notaIdx]

		dlg = wx.MessageDialog(self,
			f"Remover esta nota?\n\n{nota['nota']}",
			"Confirmar remoção",
			wx.YES_NO | wx.ICON_WARNING)
		self._bind_global_shortcuts_to_dialog(dlg)
		if dlg.ShowModal() == wx.ID_YES:
			try:
				self.notas.remove(nota)
				try:
					self.indexNotasPorLivro[self.livroAtual].remove(nota)
				except Exception:
					pass
				self.notesManager.remove(nota)
				try:
					self.lista.Delete(idx)
					try:
						self._notasLista.remove(nota)
					except Exception:
						pass
					if not self._notasLista and self._temHeaderNotas:
						self.lista.Delete(numVersos)
						self._temHeaderNotas = False
					if ui:
						ui.message("Nota removida com sucesso")
					self._renderLeituraCapitulo(self.livroAtual, self.capituloAtual,
						[self._formatVersoLine(v, any(s is v for s in self._versosSelecionados)) for v in self._versosLista],
						self._notasLista)
				except Exception:
					self.mostrarVersiculos(self.livroAtual, self.capituloAtual)
			except Exception as e:
				if ui:
					ui.message(f"Erro ao remover nota: {e}")
		dlg.Destroy()

	def buscar(self):
		self._pararLeituraSeAtiva()
		dlg = wx.Dialog(self, title="Pesquisar na Bíblia" + (f" – {self.versaoAtual}" if self.versaoAtual else ""))
		vbox = wx.BoxSizer(wx.VERTICAL)

		try:
			lblTermo = wx.StaticText(dlg, label="Termo de busca:")
			txtTermo = wx.TextCtrl(dlg, name="Termo de busca")
			vbox.Add(lblTermo, 0, wx.ALL, 5)
			vbox.Add(txtTermo, 0, wx.EXPAND | wx.ALL, 5)

			chkPalavraInteira = wx.CheckBox(dlg, label="Coincidir palavra inteira")
			chkSemAcento = wx.CheckBox(dlg, label="Ignorar acentos (recomendado)")
			chkSemAcento.SetValue(True)
			vbox.Add(chkPalavraInteira, 0, wx.ALL, 5)
			vbox.Add(chkSemAcento, 0, wx.ALL, 5)

			lblLivro = wx.StaticText(dlg, label="Filtrar por livro (opcional):")
			displayByKey = {}
			for key in self.bibleManager.bible_tree.keys():
				displayByKey[key] = NOMES_LIVROS.get(key, key)
			keyByDisplay = {display: key for key, display in displayByKey.items()}

			choices = ["(Todos)"] + list(keyByDisplay.keys())
			cmbLivro = wx.ComboBox(dlg, choices=choices, style=wx.CB_DROPDOWN | wx.CB_READONLY, name="Filtrar por livro")
			cmbLivro.SetSelection(0)
			vbox.Add(lblLivro, 0, wx.ALL, 5)
			vbox.Add(cmbLivro, 0, wx.EXPAND | wx.ALL, 5)

			hbox = wx.BoxSizer(wx.HORIZONTAL)
			btnOK = wx.Button(dlg, wx.ID_OK, "Pesquisar")
			btnCancel = wx.Button(dlg, wx.ID_CANCEL, "Cancelar")
			hbox.Add(btnOK, 0, wx.ALL, 5)
			hbox.Add(btnCancel, 0, wx.ALL, 5)
			vbox.Add(hbox, 0, wx.ALIGN_RIGHT | wx.ALL, 5)

			dlg.SetSizerAndFit(vbox)
			dlg.CenterOnParent()
			self._bind_global_shortcuts_to_dialog(dlg)

			res = dlg.ShowModal()

			termo = txtTermo.GetValue().strip()
			palavraInteira = chkPalavraInteira.GetValue()
			ignorarAcento = chkSemAcento.GetValue()
			livroSelecionado = cmbLivro.GetStringSelection()

			dlg.Destroy()

			wx.SafeYield()

			if res == wx.ID_OK:
				filtroLivroKey = None
				if livroSelecionado != "(Todos)":
					filtroLivroKey = keyByDisplay.get(livroSelecionado)

				if termo:
					self._ultimoTermoBusca = termo
					self._ultimoFiltroLivro = filtroLivroKey
					if ignorarAcento:
						termoBase = normalizar(termo)
						cacheNormalizado = self.bibleManager.textos_normalizados()
						def textoProcessado(v):
							t = cacheNormalizado.get(id(v))
							return t if t is not None else normalizar(v["texto"])
					else:
						termoBase = termo
						def textoProcessado(v): return v["texto"]
					if palavraInteira:
						padrao = re.compile(rf"\b{re.escape(termoBase)}\b", re.IGNORECASE)
					else:
						padrao = re.compile(re.escape(termoBase), re.IGNORECASE)

					if filtroLivroKey:
						iterator_fonte = (
							v for caps in self.bibleManager.bible_tree.get(filtroLivroKey, {}).values()
							for v in caps
						)
					else:
						iterator_fonte = (
							v for lista_versos in self.bibleManager.indexPorLivro.values()
							for v in lista_versos
						)

					resultados = []
					try:
						count_check = 0
						for v in iterator_fonte:
							if count_check % 3000 == 0:
								wx.SafeYield()
							count_check += 1
							if padrao.search(textoProcessado(v)):
								resultados.append(v)
					except Exception:
						if ui:
							ui.message("Erro durante a pesquisa.")
						return

					self._push_navigation_state()
					self.resultadosBusca = resultados
					self.paginaAtual = 0
					self.mostrarResultadosBusca()

		except Exception:
			try:
				dlg.Destroy()
			except Exception:
				pass
			if ui:
				ui.message("Não é possível pesquisar nesta versão.")

	def irParaNumero(self):
		if self.nivel not in ("capitulos", "versiculos"):
			self.anunciar("Disponível apenas na lista de capítulos ou versículos.")
			return

		if self.nivel == "capitulos":
			caps = self.capitulos
			if not caps:
				return
			nomeLivro = NOMES_LIVROS.get(self.livroAtual, self.livroAtual)
			prompt = f"{nomeLivro} — Digite o número do capítulo (1–{caps[-1]}):"
		else:
			numVersos = len(self._versosLista)
			nomeLivro = NOMES_LIVROS.get(self.livroAtual, self.livroAtual)
			prompt = f"{nomeLivro} {self.capituloAtual} — Digite o número do versículo (1–{numVersos}):"

		dlg = wx.TextEntryDialog(self, prompt, "Ir para número")
		self._bind_global_shortcuts_to_dialog(dlg)
		if dlg.ShowModal() == wx.ID_OK:
			texto = dlg.GetValue().strip()
			dlg.Destroy()
			if not texto.isdigit():
				self.anunciar("Entrada inválida. Digite apenas números.")
				return
			num = int(texto)
			if self.nivel == "capitulos":
				if num in caps:
					idx = caps.index(num)
					self.lista.SetSelection(idx)
					self.lista.EnsureVisible(idx)
					self.lista.SetFocus()
				else:
					wx.MessageBox(
						f"O capítulo {num} não existe em {nomeLivro}.\nEscolha um capítulo entre 1 e {caps[-1]}.",
						"Capítulo não encontrado",
						wx.OK | wx.ICON_WARNING
					)
			else:
				versos = [v["versiculo"] for v in self._versosLista]
				if num in versos:
					idx = versos.index(num)
					self.lista.SetSelection(idx)
					self.lista.EnsureVisible(idx)
					self.lista.SetFocus()
					v_obj = self._versosLista[idx]
					self.anunciar(f"{v_obj['versiculo']}: {v_obj['texto']}")
				else:
					wx.MessageBox(
						f"O versículo {num} não existe em {nomeLivro} {self.capituloAtual}.\nEscolha um versículo entre 1 e {numVersos}.",
						"Versículo não encontrado",
						wx.OK | wx.ICON_WARNING
					)
		else:
			dlg.Destroy()

	def irParaReferencia(self):
		self._pararLeituraSeAtiva()
		while True:
			dlg = wx.TextEntryDialog(self, "Digite a referência (Ex: Jo 3:16, Gn 1 1, 3Jo 1):", "Ir para referência")
			self._bind_global_shortcuts_to_dialog(dlg)
			if dlg.ShowModal() == wx.ID_OK:
				texto = dlg.GetValue().strip()
				dlg.Destroy()
				if not texto:
					continue

				match = re.match(r"^(\d?\s*[a-zA-Z\u00C0-\u00FF]+)[\s\.]*(\d+)[:\.\s]*(\d*)$", texto)
				if match:
					livro_str = match.group(1).strip()
					cap_str = match.group(2)
					vers_str = match.group(3)

					livro_key = None

					for sigla in NOMES_LIVROS:
						if sigla.lower() == livro_str.lower():
							livro_key = sigla
							break

					if not livro_key:
						busca = normalizar(livro_str)
						for sigla in NOMES_LIVROS:
							if normalizar(sigla) == busca:
								livro_key = sigla
								break

					if not livro_key:
						busca = normalizar(livro_str)
						for sigla, nome in NOMES_LIVROS.items():
							if normalizar(nome).startswith(busca):
								livro_key = sigla
								break

					if not livro_key:
						wx.MessageBox("Livro não encontrado.", "Erro", wx.OK | wx.ICON_ERROR)
						continue

					try:
						cap = int(cap_str)
						caps_livro = self.bibleManager.bible_tree.get(livro_key)

						if not caps_livro:
							wx.MessageBox(f"O livro de {NOMES_LIVROS.get(livro_key, livro_key)} não está disponível nesta versão da Bíblia.", "Indisponível", wx.OK | wx.ICON_WARNING)
							continue

						if cap not in caps_livro:
							wx.MessageBox(f"Capítulo {cap} não encontrado em {NOMES_LIVROS.get(livro_key, livro_key)}.", "Erro", wx.OK | wx.ICON_ERROR)
							continue

						self._push_navigation_state()
						self.mostrarVersiculos(livro_key, cap)

						if vers_str:
							vers = int(vers_str)
							versos_cap = self.bibleManager.bible_tree[livro_key][cap]
							try:
								pos = [v["versiculo"] for v in versos_cap].index(vers)
								self.lista.SetSelection(pos)
								self.lista.EnsureVisible(pos)
								self.lista.SetFocus()
								v_obj = versos_cap[pos]
								texto_anuncio = f"{v_obj['versiculo']}: {v_obj['texto']}"
								self.anunciar(texto_anuncio)
							except ValueError:
								wx.MessageBox(f"Versículo {vers} não encontrado.", "Erro", wx.OK | wx.ICON_ERROR)
						break
					except Exception:
						wx.MessageBox("Referência inválida.", "Erro", wx.OK | wx.ICON_ERROR)
						continue
				else:
					wx.MessageBox("Formato inválido. Use Ex: Jo 3:16", "Erro", wx.OK | wx.ICON_ERROR)
					continue
			else:
				dlg.Destroy()
				break

	def mostrarResultadosBusca(self):
		self._pararLeituraSeAtiva()
		self.nivel = "busca"
		self._trocarLista(usarListBox=True)
		self._resetMarksForLevel()
		self.lista.Freeze()
		self.lista.Clear()
		inicio = self.paginaAtual * self.itensPorPagina
		fim = inicio + self.itensPorPagina
		pagina = self.resultadosBusca[inicio:fim]
		linhas = [
			f"{v['texto']} - {NOMES_LIVROS.get(v['livro'], v['livro'])} {v['capitulo']}:{v['versiculo']}"
			for v in pagina
		]
		if linhas:
			self.lista.AppendItems(linhas)
		self.lista.Thaw()

		if linhas:
			self.lista.SetSelection(0)
		else:
			self.lista.SetSelection(wx.NOT_FOUND)

		total = len(self.resultadosBusca)
		totalPaginas = (total - 1) // self.itensPorPagina if total > 0 else 0

		self.SetTitle("Open Bible" + (f" – {self.versaoAtual}" if self.versaoAtual else "") + f" – Resultados da busca (página {self.paginaAtual+1} de {totalPaginas+1})")

		if ui:
			msg = f"Foram encontrados {total} versículos. Página {self.paginaAtual+1} de {totalPaginas+1}."
			ui.message(msg)

		self._updateButtonsForSearch()

		wx.CallAfter(self._ensureListFocus)

		try:
			self._atualizarContexto(livro=None, capitulo=None)
			self.txtLeitura.Freeze()
			self.txtLeitura.SetValue("\n".join(linhas))
			self.txtLeitura.ShowPosition(0)
			self.txtLeitura.Thaw()
		except Exception:
			pass
		self.leituraIndice = 0
		self._leituraTotalVersos = 0

	def paginaAnterior(self):
		if self.nivel == "busca" and self.paginaAtual > 0:
			self.paginaAtual -= 1
			self.mostrarResultadosBusca()

	def paginaProxima(self):
		if self.nivel == "busca":
			totalPaginas = (len(self.resultadosBusca) - 1) // self.itensPorPagina if self.resultadosBusca else 0
			if self.paginaAtual < totalPaginas:
				self.paginaAtual += 1
				self.mostrarResultadosBusca()

	def limparBusca(self):
		self.resultadosBusca = []
		self.paginaAtual = 0
		self.btnLimparBusca.Disable()
		if not self._restore_navigation_state():
			self.mostrarLivros()

	def _formatFavoritoLinha(self, fav):
		livroNome = NOMES_LIVROS.get(fav["livro"], fav["livro"])
		return f"{fav['texto']} - {livroNome} {fav['capitulo']}:{fav['versiculo']}"

	def adicionarFavoritoAtual(self):
		items = []

		if self.nivel == "versiculos":
			if self._versosSelecionados:
				for v in sorted(self._versosSelecionados, key=lambda x: x["versiculo"]):
					items.append({
						"livro": self.livroAtual,
						"capitulo": self.capituloAtual,
						"versiculo": v["versiculo"],
						"texto": v["texto"]
					})
			else:
				idx = self.lista.GetSelection()
				numVersos = len(self._versosLista)
				if idx == wx.NOT_FOUND or idx >= numVersos:
					if ui:
						ui.message("Selecione um versículo para favoritar")
					return
				v = self._versosLista[idx]
				items.append({
					"livro": self.livroAtual,
					"capitulo": self.capituloAtual,
					"versiculo": v["versiculo"],
					"texto": v["texto"]
				})
		elif self.nivel == "busca":
			idx = self.lista.GetSelection()
			if idx == wx.NOT_FOUND:
				if ui:
					ui.message("Selecione um resultado para favoritar")
				return
			inicio = self.paginaAtual * self.itensPorPagina
			realIdx = inicio + idx
			if 0 <= realIdx < len(self.resultadosBusca):
				v = self.resultadosBusca[realIdx]
				items.append({
					"livro": v["livro"],
					"capitulo": v["capitulo"],
					"versiculo": v["versiculo"],
					"texto": v["texto"]
				})
			else:
				if ui:
					ui.message("Seleção inválida para favoritar")
				return
		else:
			if ui:
				ui.message("Ctrl+F funciona em capítulos (versículos) e nos resultados da busca")
			return

		self.favoritesManager.add_many(items)
		self.favoritos = self.favoritesManager.all()
		if ui:
			if len(items) == 1:
				fav = items[0]
				livroNome = NOMES_LIVROS.get(fav["livro"], fav["livro"])
				ui.message(f"Favorito adicionado: {livroNome} {fav['capitulo']}:{fav['versiculo']}")
			else:
				livroNome = NOMES_LIVROS.get(self.livroAtual or items[0]["livro"], self.livroAtual or items[0]["livro"])
				ui.message(f"{len(items)} favoritos adicionados em {livroNome}")

	def removerFavoritoAtual(self):
		if self.nivel != "favoritos":
			return
		idx = self.lista.GetSelection()
		if idx == wx.NOT_FOUND:
			return
		inicio = self.favPaginaAtual * self.favItensPorPagina
		realIdx = inicio + idx
		if 0 <= realIdx < len(self.favoritos):
			fav = self.favoritos[realIdx]
			if wx.MessageBox(f"Remover favorito?\n\n{self._formatFavoritoLinha(fav)}", "Confirmar remoção", wx.YES_NO | wx.ICON_QUESTION) == wx.YES:
				self.favoritesManager.remove_at_index(realIdx)
				self.favoritos = self.favoritesManager.all()
				totalPaginas = (len(self.favoritos) - 1) // self.favItensPorPagina if self.favoritos else 0
				if self.favPaginaAtual > totalPaginas:
					self.favPaginaAtual = max(0, totalPaginas)
				self.mostrarFavoritos()
				if ui:
					ui.message("Favorito removido")

	def mostrarFavoritos(self):
		self._pararLeituraSeAtiva()
		self._leituraDoPlano = False
		self.nivel = "favoritos"
		self._trocarLista(usarListBox=True)
		self._resetMarksForLevel()
		self.lista.Freeze()
		self.lista.Clear()
		inicio = self.favPaginaAtual * self.favItensPorPagina
		fim = inicio + self.favItensPorPagina
		pagina = self.favoritos[inicio:fim]
		linhas = [self._formatFavoritoLinha(f) for f in pagina]
		if linhas:
			self.lista.AppendItems(linhas)
		self.lista.Thaw()
		if linhas:
			self.lista.SetSelection(0)
		else:
			self.lista.SetSelection(wx.NOT_FOUND)
		total = len(self.favoritos)
		totalPaginas = (total - 1) // self.favItensPorPagina if total > 0 else 0
		self.SetTitle("Open Bible" + (f" – {self.versaoAtual}" if self.versaoAtual else "") + f" – Favoritos (página {self.favPaginaAtual+1} de {totalPaginas+1})")
		if ui:
			ui.message(f"{total} favoritos. Página {self.favPaginaAtual+1} de {totalPaginas+1}.")
		self._updateButtonsForFavorites()
		wx.CallAfter(self._ensureListFocus)
		try:
			self._atualizarContexto(livro=None, capitulo=None)
			self.txtLeitura.Freeze()
			self.txtLeitura.SetValue("\n".join(linhas))
			self.txtLeitura.ShowPosition(0)
			self.txtLeitura.Thaw()
		except Exception:
			pass
		self.leituraIndice = 0
		self._leituraTotalVersos = 0

	def paginaFavoritosAnterior(self):
		if self.nivel == "favoritos" and self.favPaginaAtual > 0:
			self.favPaginaAtual -= 1
			self.mostrarFavoritos()

	def paginaFavoritosProxima(self):
		if self.nivel == "favoritos":
			totalPaginas = (len(self.favoritos) - 1) // self.favItensPorPagina if self.favoritos else 0
			if self.favPaginaAtual < totalPaginas:
				self.favPaginaAtual += 1
				self.mostrarFavoritos()

	def mostrarCapitulosLidos(self):
		self._pararLeituraSeAtiva()
		self._leituraDoPlano = False
		self.nivel = "lidos"
		self._trocarLista(usarListBox=True)
		self._resetMarksForLevel()

		self.lidosLista = self.readManager.all()
		ordem_livros = list(NOMES_LIVROS.keys())
		def sort_key(x):
			try:
				idx = ordem_livros.index(x["livro"])
			except ValueError:
				idx = 999
			return idx, x["capitulo"]
		self.lidosLista.sort(key=sort_key)

		self.lista.Freeze()
		self.lista.Clear()

		inicio = self.lidosPaginaAtual * self.lidosItensPorPagina
		fim = inicio + self.lidosItensPorPagina
		pagina = self.lidosLista[inicio:fim]

		linhas = [f"{NOMES_LIVROS.get(l['livro'], l['livro'])} - Capítulo {l['capitulo']}" for l in pagina]

		if linhas:
			self.lista.AppendItems(linhas)
		self.lista.Thaw()

		if linhas:
			self.lista.SetSelection(0)
		else:
			self.lista.SetSelection(wx.NOT_FOUND)

		total = len(self.lidosLista)
		totalPaginas = (total - 1) // self.lidosItensPorPagina if total > 0 else 0

		self.SetTitle("Open Bible" + (f" – {self.versaoAtual}" if self.versaoAtual else "") + f" – Capítulos Lidos (página {self.lidosPaginaAtual+1} de {totalPaginas+1})")
		if ui:
			ui.message(f"{total} capítulos lidos. Página {self.lidosPaginaAtual+1} de {totalPaginas+1}.")

		self._updateButtonsForLidos()
		wx.CallAfter(self._ensureListFocus)

		try:
			self._atualizarContexto(livro=None, capitulo=None)
			self.txtLeitura.Freeze()
			self.txtLeitura.SetValue("\n".join(linhas))
			self.txtLeitura.ShowPosition(0)
			self.txtLeitura.Thaw()
		except Exception:
			pass
		self.leituraIndice = 0
		self._leituraTotalVersos = 0

	def _navToLidos(self):
		self._push_navigation_state()
		self.mostrarCapitulosLidos()

	def _navToFavoritos(self):
		self._push_navigation_state()
		self.mostrarFavoritos()

	def paginaLidosAnterior(self):
		if self.nivel == "lidos" and self.lidosPaginaAtual > 0:
			self.lidosPaginaAtual -= 1
			self.mostrarCapitulosLidos()

	def paginaLidosProxima(self):
		if self.nivel == "lidos":
			totalPaginas = (len(self.lidosLista) - 1) // self.lidosItensPorPagina if self.lidosLista else 0
			if self.lidosPaginaAtual < totalPaginas:
				self.lidosPaginaAtual += 1
				self.mostrarCapitulosLidos()

	def _updateButtonsForPlano(self):
		self.btnAnterior.Disable()
		self.btnProximo.Disable()
		self.btnCopiar.Disable()
		self.btnAdicionarNota.Disable()
		self.btnRemoverNota.Disable()
		self.btnMarcarLido.Disable()
		self.btnPagAnterior.Disable()
		self.btnPagProxima.Disable()
		self.btnLimparBusca.Disable()
		self.btnBuscar.Enable()
		self.btnFavoritos.Enable()

		# Plano (uma só tela): só o botão de situação e o Continuar.
		# O "Ir para o dia do plano" NÃO aparece aqui — o popup com
		# os dias faz o papel dele. "Buscar na Bíblia" e "Favoritos"
		# não aparecem em nenhuma tela do plano.
		botoes = [self.btnStatusPlano, self.btnContinuarPlano]
		self.btnStatusPlano.Enable()
		self.btnContinuarPlano.Enable()
		self._updateVisibleButtons(botoes)

	def _itensEscolhaDiaPlano(self):
		"""Itens do popup de dias: "Dia N de 365 — <data>", com
		" — concluído" no fim dos dias já lidos por inteiro."""
		itens = []
		for n in range(1, 366):
			sufixo = " — concluído" if self.planManager.dia_concluido(n) else ""
			itens.append(f"Dia {n} de 365 — {self.planManager.data_do_dia_texto(n)}{sufixo}")
		return itens

	def _atualizarItensEscolhaDia(self):
		"""Refaz os itens do popup (o "concluído" muda quando um dia
		é lido) mantendo o dia selecionado."""
		try:
			sel = self.escolhaDiaPlano.GetSelection()
			self.escolhaDiaPlano.SetItems(self._itensEscolhaDiaPlano())
			if sel != wx.NOT_FOUND:
				self.escolhaDiaPlano.SetSelection(sel)
		except Exception:
			pass

	def _aoEscolherDiaPlano(self, event):
		"""Escolheu um dia no popup: mostra o detalhe dele na mesma
		tela, sem Enter. O foco fica no popup, para continuar
		navegando com as setas."""
		idx = self.escolhaDiaPlano.GetSelection()
		if idx == wx.NOT_FOUND:
			return
		dia = idx + 1
		if 1 <= dia <= 365:
			self._mostrarDetalheDiaPlano(dia, anunciar=True)

	def _mostrarDetalheDiaPlano(self, dia, anunciar=True):
		"""Detalhe de um dia do plano na mesma tela: leituras com o
		seu estado ("— concluído" / "— incompleto"), linha do dia e
		botão de situação. Não muda o nível nem empilha navegação —
		só olhar outro dia não muda onde o leitor está."""
		dia = min(max(int(dia), 1), 365)
		self.planoDiaAtual = dia
		self.planoLeituras = self.planManager.dia(dia)

		linhas = []
		for sigla, cap in self.planoLeituras:
			nome = NOMES_LIVROS.get(sigla, sigla)
			marcado = " — concluído" if self.readManager.is_read(sigla, cap) else " — incompleto"
			linhas.append(f"{nome} {cap}{marcado}")

		self.lista.Freeze()
		self.lista.Clear()
		if linhas:
			self.lista.AppendItems(linhas)
		self.lista.Thaw()

		if linhas:
			self.lista.SetSelection(0)
		else:
			self.lista.SetSelection(wx.NOT_FOUND)

		concluido = self.planManager.dia_concluido(dia)
		sufixo = " — concluído" if concluido else ""
		linha_dia = f"Dia {dia} de 365 — {self.planManager.data_do_dia_texto(dia)}{sufixo}"
		status = self.planManager.status_em_dia()
		self.SetTitle("Open Bible" + (f" – {self.versaoAtual}" if self.versaoAtual else "") + f" – Plano de leitura, dia {dia} de 365{sufixo}")
		try:
			self.btnStatusPlano.SetLabel(status)
			self._atualizarItensEscolhaDia()
			self.escolhaDiaPlano.SetSelection(dia - 1)
		except Exception:
			pass

		try:
			self._atualizarContexto(livro=None, capitulo=None)
			self.txtLeitura.Freeze()
			self.txtLeitura.SetValue("\n".join([linha_dia] + linhas))
			self.txtLeitura.SetInsertionPoint(0)
			self.txtLeitura.ShowPosition(0)
			self.txtLeitura.Thaw()
		except Exception:
			pass
		self.leituraIndice = 0
		self._leituraTotalVersos = 0
		if anunciar:
			self.anunciar(f"Dia {dia} de 365, {self.planManager.data_do_dia_texto(dia)}. {status}.{' Concluído.' if concluido else ''}")

	def _mostrarDetalhesStatusPlano(self):
		"""Detalhes da situação do plano (botão "Em dia" / "N dias
		perdidos"): nome do plano, dia atual com a porcentagem,
		data de início (a data do dia 1) e data do término (a data
		do dia 365), e os botões "Lembrete" e "Restaurar plano para
		os padrões". Restaurar pede confirmação primeiro ("Tem
		certeza? ..."): apaga o progresso do plano em
		plano_progresso.json e desmarca os capítulos do plano em
		capitulos_lidos.json — capítulos lidos fora do plano são
		mantidos — mas NÃO apaga os lembretes configurados. Depois
		de restaurar, volta para a tela de boas-vindas. As
		informações ficam em texto fixo, e o NVDA lê o conteúdo
		do diálogo diretamente ao abrir; o Tab chega aos botões.
		Abaixo das informações, uma linha de aviso junto ao botão
		Restaurar: só restaurar se tiver certeza. O foco inicial
		é o botão "Lembrete", e o botão padrão (Enter) é o
		"Fechar" — o "Restaurar" nunca é o foco inicial nem o
		padrão."""
		pm = self.planManager
		dia = pm.get_dia_atual()
		porcentagem = int(dia * 100 / 365)
		inicio = pm.data_do_dia_texto_com_ano(1)
		termino = pm.data_do_dia_texto_com_ano(365)
		dlg = wx.Dialog(self, title="Situação do plano de leitura")
		# Texto fixo: o NVDA lê as informações diretamente ao
		# abrir o diálogo, sem precisar navegar com as setas.
		texto = wx.StaticText(dlg, label=f"Plano de Leitura da Bíblia em 1 Ano\n\nDia {dia} de 365 ({porcentagem}%)\n\nData de início: {inicio}\nData do término: {termino}")
		# Os botões são criados na ordem do Tab: Lembrete, Restaurar,
		# Fechar. No wx, o primeiro botão criado é o que recebe o
		# foco inicial — por isso o Restaurar nunca pode ser criado
		# primeiro: ele é o botão perigoso (apaga o plano) e um
		# Enter errado apagaria o progresso.
		btnLembrete = wx.Button(dlg, label="Lembrete")
		btnRestaurar = wx.Button(dlg, label="Restaurar plano para os padrões")
		btnFechar = wx.Button(dlg, label="Fechar")
		btnFechar.Bind(wx.EVT_BUTTON, lambda e: dlg.EndModal(wx.ID_OK))

		def _aoLembrete(event):
			if self._dialogoLembretePlano():
				self.anunciar("Lembretes do plano salvos.")

		btnLembrete.Bind(wx.EVT_BUTTON, _aoLembrete)

		def _aoRestaurar(event):
			confirmar = wx.MessageBox("Tem certeza? Isso apaga todo o progresso do plano, volta para o dia 1 e desmarca os capítulos do plano como não lidos.", "Restaurar plano", wx.YES_NO | wx.ICON_WARNING)
			if confirmar != wx.YES:
				return
			pm.restaurar_plano()
			dlg.EndModal(wx.ID_OK)

		btnRestaurar.Bind(wx.EVT_BUTTON, _aoRestaurar)
		# Aviso curto junto ao botão perigoso: o NVDA lê o texto
		# fixo do diálogo ao abrir, então o aviso é lido junto
		# com as informações.
		aviso = wx.StaticText(dlg, label="Atenção: restaurar apaga todo o progresso do plano. Só faça se tiver certeza.")
		sizer = wx.BoxSizer(wx.VERTICAL)
		sizer.Add(texto, 0, wx.ALL, 12)
		sizer.Add(aviso, 0, wx.ALL, 12)
		sizerBotoes = wx.BoxSizer(wx.HORIZONTAL)
		sizerBotoes.Add(btnLembrete, 0, wx.ALL, 6)
		sizerBotoes.Add(btnRestaurar, 0, wx.ALL, 6)
		sizerBotoes.Add(btnFechar, 0, wx.ALL, 6)
		sizer.Add(sizerBotoes, 0, wx.ALL | wx.ALIGN_CENTER, 6)
		dlg.SetSizer(sizer)
		sizer.Fit(dlg)
		self._bind_global_shortcuts_to_dialog(dlg)
		# Foco inicial no Lembrete (primeiro botão, seguro) e botão
		# padrão no Fechar: o Enter fecha o diálogo e nunca restaura
		# o plano por acidente.
		btnFechar.SetDefault()
		btnLembrete.SetFocus()
		dlg.ShowModal()
		dlg.Destroy()
		if not pm.foi_iniciado():
			# Restaurou: volta para a tela de boas-vindas. Se o
			# leitor fechar a tela de boas-vindas sem iniciar, a
			# tela do plano mostra o dia 1 de novo.
			self.abrirPlano()
			if not pm.foi_iniciado():
				self._mostrarDetalheDiaPlano(1, anunciar=False)

	def _dialogoLembretePlano(self):
		"""Configura os lembretes do plano: cada lembrete tem a sua
		própria caixa para ligar/desligar e a sua hora e minuto em
		caixas de rolagem (setas para cima/baixo, sem precisar
		digitar). Um lembrete só avisa quando a caixa dele está
		marcada; caixa desmarcada desliga aquele lembrete. Abaixo,
		dois lembretes de repetição: "Repetir a cada 30 minutos"
		e "Repetir a cada 60 minutos" — só uma das duas fica
		marcada (marcar uma desmarca a outra); enquanto o dia não
		estiver concluído, o aviso volta a cada 30 ou 60 minutos
		depois do último aviso do dia. Devolve True se salvou."""
		pm = self.planManager
		hora1, ativo1, hora2, ativo2 = pm.get_lembretes()
		rep30, rep60 = pm.get_repeticao()

		def _partes(horario, padrao_hora, padrao_minuto):
			"""Devolve (hora, minuto) de um horário "HH:MM" salvo;
			sem horário salvo, usa o padrão."""
			try:
				hora, minuto = horario.split(":")
				return int(hora), int(minuto)
			except Exception:
				return padrao_hora, padrao_minuto

		h1, m1 = _partes(hora1, 8, 0)
		h2, m2 = _partes(hora2, 20, 0)
		dlg = wx.Dialog(self, title="Lembrete do plano de leitura")
		texto = wx.StaticText(dlg, label="O Open Bible avisa na hora da leitura do dia, com uma notificação do Windows e um anúncio do NVDA.\n\nMarque a caixa do lembrete e escolha a hora e o minuto com as setas (sem precisar digitar). PageUp e PageDown avançam de 10 em 10, Home vai ao início e End vai ao fim. Deixe a caixa desmarcada para desligar aquele lembrete.\n\nSe marcar \"Repetir a cada 30 minutos\" ou \"Repetir a cada 60 minutos\" (só uma das duas fica marcada), o aviso volta a cada 30 ou 60 minutos enquanto o dia não estiver concluído — para o caso de perder o primeiro aviso.\n\nSe o computador estiver desligado ou o NVDA fechado na hora, o aviso não aparece.")
		chk1 = wx.CheckBox(dlg, label="Lembrete 1")
		chk1.SetValue(ativo1)
		rotHora1 = wx.StaticText(dlg, label="Hora:")
		spinHora1 = wx.SpinCtrl(dlg, min=0, max=23, initial=h1)
		acessivelHora1 = _definir_nome_acessivel(spinHora1, "Hora do lembrete 1")
		_ligar_saltos_caixa_rolagem(spinHora1, 0, 23)
		rotMin1 = wx.StaticText(dlg, label="Minuto:")
		spinMin1 = wx.SpinCtrl(dlg, min=0, max=59, initial=m1)
		acessivelMin1 = _definir_nome_acessivel(spinMin1, "Minuto do lembrete 1")
		_ligar_saltos_caixa_rolagem(spinMin1, 0, 59)
		chk2 = wx.CheckBox(dlg, label="Lembrete 2")
		chk2.SetValue(ativo2)
		rotHora2 = wx.StaticText(dlg, label="Hora:")
		spinHora2 = wx.SpinCtrl(dlg, min=0, max=23, initial=h2)
		acessivelHora2 = _definir_nome_acessivel(spinHora2, "Hora do lembrete 2")
		_ligar_saltos_caixa_rolagem(spinHora2, 0, 23)
		rotMin2 = wx.StaticText(dlg, label="Minuto:")
		spinMin2 = wx.SpinCtrl(dlg, min=0, max=59, initial=m2)
		acessivelMin2 = _definir_nome_acessivel(spinMin2, "Minuto do lembrete 2")
		_ligar_saltos_caixa_rolagem(spinMin2, 0, 59)
		chkRep30 = wx.CheckBox(dlg, label="Repetir a cada 30 minutos")
		chkRep30.SetValue(rep30)
		chkRep60 = wx.CheckBox(dlg, label="Repetir a cada 60 minutos")
		chkRep60.SetValue(rep60)

		def _aoRep30(event):
			# Só uma repetição fica marcada: marcar a de 30
			# desmarca a de 60.
			if chkRep30.GetValue():
				chkRep60.SetValue(False)

		def _aoRep60(event):
			if chkRep60.GetValue():
				chkRep30.SetValue(False)

		chkRep30.Bind(wx.EVT_CHECKBOX, _aoRep30)
		chkRep60.Bind(wx.EVT_CHECKBOX, _aoRep60)
		btnSalvar = wx.Button(dlg, label="Salvar")
		btnCancelar = wx.Button(dlg, label="Cancelar")
		btnCancelar.Bind(wx.EVT_BUTTON, lambda e: dlg.EndModal(wx.ID_CANCEL))

		def _aoSalvar(event):
			t1 = "%02d:%02d" % (spinHora1.GetValue(), spinMin1.GetValue())
			t2 = "%02d:%02d" % (spinHora2.GetValue(), spinMin2.GetValue())
			a1 = chk1.GetValue()
			a2 = chk2.GetValue()
			try:
				pm.set_lembretes(t1, a1, t2, a2)
				pm.set_repeticao(chkRep30.GetValue(), chkRep60.GetValue())
			except ValueError:
				wx.MessageBox("Horário inválido. Use a hora de 0 a 23 e o minuto de 0 a 59.", "Lembrete", wx.OK | wx.ICON_ERROR)
				self.anunciar("Horário inválido.")
				return
			dlg.EndModal(wx.ID_OK)

		btnSalvar.Bind(wx.EVT_BUTTON, _aoSalvar)
		sizer = wx.BoxSizer(wx.VERTICAL)
		sizer.Add(texto, 0, wx.ALL, 12)
		linha1 = wx.BoxSizer(wx.HORIZONTAL)
		linha1.Add(chk1, 0, wx.ALL | wx.ALIGN_CENTER_VERTICAL, 6)
		linha1.Add(rotHora1, 0, wx.ALL | wx.ALIGN_CENTER_VERTICAL, 6)
		linha1.Add(spinHora1, 0, wx.ALL | wx.ALIGN_CENTER_VERTICAL, 6)
		linha1.Add(rotMin1, 0, wx.ALL | wx.ALIGN_CENTER_VERTICAL, 6)
		linha1.Add(spinMin1, 0, wx.ALL | wx.ALIGN_CENTER_VERTICAL, 6)
		sizer.Add(linha1, 0, wx.ALL, 6)
		linha2 = wx.BoxSizer(wx.HORIZONTAL)
		linha2.Add(chk2, 0, wx.ALL | wx.ALIGN_CENTER_VERTICAL, 6)
		linha2.Add(rotHora2, 0, wx.ALL | wx.ALIGN_CENTER_VERTICAL, 6)
		linha2.Add(spinHora2, 0, wx.ALL | wx.ALIGN_CENTER_VERTICAL, 6)
		linha2.Add(rotMin2, 0, wx.ALL | wx.ALIGN_CENTER_VERTICAL, 6)
		linha2.Add(spinMin2, 0, wx.ALL | wx.ALIGN_CENTER_VERTICAL, 6)
		sizer.Add(linha2, 0, wx.ALL, 6)
		sizer.Add(chkRep30, 0, wx.ALL, 6)
		sizer.Add(chkRep60, 0, wx.ALL, 6)
		sizerBotoes = wx.BoxSizer(wx.HORIZONTAL)
		sizerBotoes.Add(btnSalvar, 0, wx.ALL, 6)
		sizerBotoes.Add(btnCancelar, 0, wx.ALL, 6)
		sizer.Add(sizerBotoes, 0, wx.ALL | wx.ALIGN_CENTER, 6)
		dlg.SetSizer(sizer)
		sizer.Fit(dlg)
		self._bind_global_shortcuts_to_dialog(dlg)
		resultado = dlg.ShowModal()
		dlg.Destroy()
		return resultado == wx.ID_OK

	def mostrarPlano(self, dia=None):
		"""Tela única do plano: em cima, um popup com os 365 dias
		(abre, navega com as setas até o dia certo); embaixo, o
		detalhe do dia escolhido — linha do dia, botão de situação,
		lista de leituras e botão Continuar. Não precisa de Enter
		para abrir o dia: escolher no popup já mostra o detalhe.
		Enter numa leitura abre o capítulo; Esc sai do plano."""
		self._pararLeituraSeAtiva()
		# O progresso pode ter mudado fora desta tela (o lembrete
		# grava "já avisado hoje" no mesmo arquivo): relê do disco.
		try:
			self.planManager.recarregar_progresso()
		except Exception:
			pass
		self.nivel = "plano"
		self._leituraDoPlano = False
		self._trocarLista(usarListBox=True)
		self._limparSelecao()
		self._resetMarksForLevel()
		if dia is None:
			dia = self.planManager.get_dia_atual()
		dia = min(max(int(dia), 1), 365)
		self._updateButtonsForPlano()
		self._mostrarDetalheDiaPlano(dia, anunciar=True)
		# Ordem de Tab: linha do dia (txtLeitura) → popup de dias →
		# botão de situação → lista de leituras → Continuar. O botão
		# "Ir para o dia do plano" fica escondido nesta tela — o
		# popup faz o papel dele.
		try:
			self.escolhaDiaPlano.MoveAfterInTabOrder(self.txtLeitura)
			self.btnStatusPlano.MoveAfterInTabOrder(self.escolhaDiaPlano)
			self.lista.MoveAfterInTabOrder(self.btnStatusPlano)
			self.btnContinuarPlano.MoveAfterInTabOrder(self.lista)
		except Exception:
			pass
		# O foco começa na linha do dia, para o NVDA anunciar o dia
		# primeiro; com Tab vem o popup, depois a situação, depois
		# a lista, depois o Continuar.
		try:
			self.txtLeitura.SetInsertionPoint(0)
		except Exception:
			pass
		wx.CallAfter(self.txtLeitura.SetFocus)

	def mostrarPlanoDia(self, dia):
		"""Compatibilidade: antes o dia abria numa tela separada;
		agora tudo fica na mesma tela do plano — só mostra o
		detalhe do dia."""
		self.mostrarPlano(dia)

	def _dialogoBoasVindasPlano(self):
		"""Tela de boas-vindas do plano: aparece só na primeira vez
		que o plano é aberto (o plano ainda não foi iniciado).
		Mostra o nome do plano, o que ele é e o crédito, com o
		botão "Iniciar plano". Devolve True se o leitor apertou
		"Iniciar plano"."""
		dlg = wx.Dialog(self, title="Plano de Leitura da Bíblia em 1 Ano")
		texto = wx.StaticText(dlg, label="Plano de Leitura da Bíblia em 1 Ano\n\nLeia a Bíblia toda em 1 ano: 365 dias, de Gênesis a Apocalipse, com alguns capítulos por dia.\n\nPlano baseado no plano público de Mateus Eleutério.")
		btnIniciar = wx.Button(dlg, label="Iniciar plano")
		btnCancelar = wx.Button(dlg, label="Cancelar")
		btnIniciar.Bind(wx.EVT_BUTTON, lambda e: dlg.EndModal(wx.ID_OK))
		btnCancelar.Bind(wx.EVT_BUTTON, lambda e: dlg.EndModal(wx.ID_CANCEL))
		sizer = wx.BoxSizer(wx.VERTICAL)
		sizer.Add(texto, 0, wx.ALL, 12)
		sizerBotoes = wx.BoxSizer(wx.HORIZONTAL)
		sizerBotoes.Add(btnIniciar, 0, wx.ALL, 6)
		sizerBotoes.Add(btnCancelar, 0, wx.ALL, 6)
		sizer.Add(sizerBotoes, 0, wx.ALL | wx.ALIGN_CENTER, 6)
		dlg.SetSizer(sizer)
		sizer.Fit(dlg)
		self._bind_global_shortcuts_to_dialog(dlg)
		resultado = dlg.ShowModal()
		dlg.Destroy()
		return resultado == wx.ID_OK

	def abrirPlano(self):
		"""Abre o plano de leitura. Na primeira vez, mostra a tela
		de boas-vindas (nome, descrição e o botão 'Iniciar
		plano'); depois de apertar o botão, o leitor escolhe em
		qual dia começar: 1 para começar hoje do zero, ou o dia
		em que já está (por exemplo, 360, para quem já acompanha
		o plano em outro aplicativo). Depois de iniciado,
		Ctrl+Shift+P vai direto para a tela do plano."""
		self._pararLeituraSeAtiva()
		if not self.planManager.total_dias():
			wx.MessageBox("O plano de leitura não foi encontrado neste complemento.", "Plano de leitura", wx.OK | wx.ICON_ERROR)
			return
		if not self.planManager.foi_iniciado():
			if not self._dialogoBoasVindasPlano():
				return
			while True:
				dlg = wx.TextEntryDialog(self, "Como você quer começar?\n\nDigite 1 para começar hoje no dia 1, ou digite o dia em que você já está (por exemplo, 360, se você já acompanha o plano em outro aplicativo).\n\nDigite o dia inicial (1 a 365):", "Iniciar plano de leitura", value="1")
				self._bind_global_shortcuts_to_dialog(dlg)
				if dlg.ShowModal() == wx.ID_OK:
					texto = dlg.GetValue().strip()
					dlg.Destroy()
					try:
						dia = int(texto)
					except ValueError:
						wx.MessageBox("Digite um número de 1 a 365.", "Erro", wx.OK | wx.ICON_ERROR)
						continue
					if not 1 <= dia <= 365:
						wx.MessageBox("Digite um número de 1 a 365.", "Erro", wx.OK | wx.ICON_ERROR)
						continue
					self.planManager.set_dia_atual(dia)
					break
				else:
					dlg.Destroy()
					return
		self._push_navigation_state()
		self.mostrarPlano()

	def irParaDiaPlano(self):
		"""Escolhe o dia do plano (1 a 365) e mostra o detalhe dele
		na mesma tela do plano."""
		self._pararLeituraSeAtiva()
		if not self.planManager.total_dias():
			wx.MessageBox("O plano de leitura não foi encontrado neste complemento.", "Plano de leitura", wx.OK | wx.ICON_ERROR)
			return
		atual = self.planManager.get_dia_atual()
		while True:
			dlg = wx.TextEntryDialog(self, "Digite o número do dia para ir até ele (1 a 365).\n\nEste botão só mostra outro dia na tela do plano — para ler um capítulo, escolha o dia e depois o capítulo.", "Ir para o dia do plano", value=str(atual))
			self._bind_global_shortcuts_to_dialog(dlg)
			if dlg.ShowModal() == wx.ID_OK:
				texto = dlg.GetValue().strip()
				dlg.Destroy()
				try:
					dia = int(texto)
				except ValueError:
					wx.MessageBox("Digite um número de 1 a 365.", "Erro", wx.OK | wx.ICON_ERROR)
					continue
				if not 1 <= dia <= 365:
					wx.MessageBox("Digite um número de 1 a 365.", "Erro", wx.OK | wx.ICON_ERROR)
					continue
				# Só vai até o dia para VER — não muda o dia atual
				# do leitor. Antes, pular para outro dia mudava onde
				# o leitor estava e a situação ("Em dia" / "dias
				# perdidos") passava a ser calculada a partir do dia
				# visto, não do dia de verdade.
				# (O break ficava dentro do "if" inválido, depois do
				# continue — era código morto, e um dia válido fazia
				# o diálogo abrir de novo sem parar.)
				break
			else:
				dlg.Destroy()
				return
		if self.nivel == "plano":
			self._navigationStack = [s for s in self._navigationStack if s.get("nivel") != "planoDia"]
			self.mostrarPlano(dia)
		else:
			self.abrirPlano()
			if self.planManager.foi_iniciado():
				self.mostrarPlano(dia)

	def _abrirCapituloPlano(self, sigla, cap):
		"""Abre um capítulo do plano com as mesmas proteções de
		abrir(): avisa se o livro ou o capítulo não existe nesta
		versão da Bíblia, em vez de travar. Não empilha o estado de
		navegação — quem chama decide se empilha (Continuar) ou não
		(Próximo, que já está dentro da leitura do dia)."""
		caps_livro = self.bibleManager.bible_tree.get(sigla)
		if not caps_livro:
			wx.MessageBox(f"O livro de {NOMES_LIVROS.get(sigla, sigla)} não está disponível nesta versão da Bíblia.", "Indisponível", wx.OK | wx.ICON_WARNING)
			return False
		if cap not in caps_livro:
			wx.MessageBox(f"Capítulo {cap} não encontrado em {NOMES_LIVROS.get(sigla, sigla)}.", "Erro", wx.OK | wx.ICON_ERROR)
			return False
		self._ultimoLivroSelecionado = sigla
		self._ultimoCapituloSelecionado = cap
		self._leituraDoPlano = True
		self.mostrarVersiculos(sigla, cap)
		return True

	def continuarPlanoDia(self):
		"""Botão "Continuar" do plano: abre o primeiro capítulo
		ainda não lido do dia escolhido (ou o primeiro, se todos
		já foram lidos)."""
		dia = self.planoDiaAtual or self.planManager.get_dia_atual()
		leituras = self.planManager.dia(dia)
		if not leituras:
			return
		alvo = None
		for sigla, cap in leituras:
			if not self.readManager.is_read(sigla, cap):
				alvo = (sigla, cap)
				break
		if alvo is None:
			alvo = leituras[0]
		self.planoDiaAtual = dia
		self.planoLeituras = leituras
		self._push_navigation_state()
		self._abrirCapituloPlano(alvo[0], alvo[1])

	def _proximoCapituloPlano(self):
		"""Botão "Próximo" dentro da leitura do plano: vai para o
		próximo capítulo do dia. Apertar "Próximo" marca como lido
		o capítulo que o leitor está deixando — só abrir um
		capítulo não marca nada. No último capítulo do dia, abre o
		diálogo de conclusão do dia — mas só se todos os capítulos
		do dia já foram lidos; se ainda faltar algum, volta para o
		primeiro capítulo não lido do dia."""
		dia = self.planoDiaAtual or self.planManager.dia_do_capitulo(self.livroAtual, self.capituloAtual)
		if not dia:
			return
		leituras = self.planManager.dia(dia)
		indice = None
		for i, (sigla, cap) in enumerate(leituras):
			if sigla == self.livroAtual and cap == self.capituloAtual:
				indice = i
				break
		if indice is None:
			return
		# Terminar o capítulo: apertar "Próximo" marca como lido o
		# capítulo que o leitor está deixando. No último capítulo
		# do dia, marcar aqui antes de conferir faz o diálogo de
		# conclusão aparecer quando todos os capítulos do dia já
		# foram terminados.
		try:
			self.readManager.mark_read(self.livroAtual, self.capituloAtual)
		except Exception:
			pass
		if indice < len(leituras) - 1:
			sigla, cap = leituras[indice + 1]
			self._abrirCapituloPlano(sigla, cap)
			return
		if self.planManager.dia_concluido(dia):
			self._dialogoConcluirDiaPlano(dia)
			return
		self.anunciar("Ainda há capítulos não lidos neste dia.")
		for sigla, cap in leituras:
			if not self.readManager.is_read(sigla, cap):
				self.planoDiaAtual = dia
				self.planoLeituras = leituras
				self._abrirCapituloPlano(sigla, cap)
				return

	def _dialogoConcluirDiaPlano(self, dia):
		"""Último capítulo do dia: o dia só fica concluído quando o
		leitor confirma aqui. "Avançar para o dia N+1" abre as
		leituras do próximo dia; "Concluir" só confirma o dia
		como lido e volta para a lista de dias ficando no mesmo
		dia — o dia atual não muda. No dia 365 não há dia
		seguinte — só "Concluir"."""
		if dia >= 365:
			dlg = wx.Dialog(self, title="Plano de leitura concluído")
			texto = wx.StaticText(dlg, label="Dia 365 de 365 concluído!\n\nParabéns, você leu a Bíblia toda em um ano!")
			btnConcluir = wx.Button(dlg, label="Concluir")
			btnConcluir.Bind(wx.EVT_BUTTON, lambda e: dlg.EndModal(wx.ID_OK))
			sizer = wx.BoxSizer(wx.VERTICAL)
			sizer.Add(texto, 0, wx.ALL, 12)
			sizer.Add(btnConcluir, 0, wx.ALL | wx.ALIGN_CENTER, 12)
			dlg.SetSizer(sizer)
			sizer.Fit(dlg)
			self._bind_global_shortcuts_to_dialog(dlg)
			if dlg.ShowModal() == wx.ID_OK:
				self.anunciar("Dia 365 de 365 concluído!")
				self.planManager.set_dia_atual(365)
				self._navigationStack = [s for s in self._navigationStack if s.get("nivel") != "planoDia"]
				self.mostrarPlano()
			dlg.Destroy()
			return
		dlg = wx.Dialog(self, title="Dia concluído")
		texto = wx.StaticText(dlg, label=f"Dia {dia} de 365 concluído, avançar para o dia {dia + 1}?")
		btnAvancar = wx.Button(dlg, label=f"Avançar para o dia {dia + 1}")
		btnConcluir = wx.Button(dlg, label="Concluir")
		btnAvancar.Bind(wx.EVT_BUTTON, lambda e: dlg.EndModal(wx.ID_YES))
		btnConcluir.Bind(wx.EVT_BUTTON, lambda e: dlg.EndModal(wx.ID_OK))
		sizer = wx.BoxSizer(wx.VERTICAL)
		sizer.Add(texto, 0, wx.ALL, 12)
		sizerBotoes = wx.BoxSizer(wx.HORIZONTAL)
		sizerBotoes.Add(btnAvancar, 0, wx.ALL, 6)
		sizerBotoes.Add(btnConcluir, 0, wx.ALL, 6)
		sizer.Add(sizerBotoes, 0, wx.ALL | wx.ALIGN_CENTER, 6)
		dlg.SetSizer(sizer)
		sizer.Fit(dlg)
		self._bind_global_shortcuts_to_dialog(dlg)
		resultado = dlg.ShowModal()
		dlg.Destroy()
		if resultado == wx.ID_YES:
			self.anunciar(f"Dia {dia} de 365 concluído!")
			self.planManager.set_dia_atual(dia + 1)
			self._navigationStack = [s for s in self._navigationStack if s.get("nivel") != "planoDia"]
			self.mostrarPlanoDia(dia + 1)
		elif resultado == wx.ID_OK:
			self.anunciar(f"Dia {dia} de 365 concluído!")
			# "Concluir" só confirma o dia como lido e fica nele:
			# o dia atual não muda e a lista continua no dia
			# concluído. Só "Avançar para o dia N+1" muda o dia
			# atual para o próximo dia.
			self._navigationStack = [s for s in self._navigationStack if s.get("nivel") != "planoDia"]
			self.mostrarPlano(dia)

	def onKeyDown(self, event):
		keyCode = event.GetKeyCode()
		ctrl = event.ControlDown()
		shift = event.ShiftDown()
		alt = event.AltDown()
		no_modifiers = not ctrl and not shift and not alt

		if self.nivel == "busca":
			if keyCode == wx.WXK_PAGEUP and no_modifiers:
				self.paginaAnterior()
				return
			if keyCode == wx.WXK_PAGEDOWN and no_modifiers:
				self.paginaProxima()
				return
		if self.nivel == "favoritos":
			if keyCode == wx.WXK_PAGEUP and no_modifiers:
				self.paginaFavoritosAnterior()
				return
			if keyCode == wx.WXK_PAGEDOWN and no_modifiers:
				self.paginaFavoritosProxima()
				return
			if keyCode == wx.WXK_DELETE and no_modifiers:
				self.removerFavoritoAtual()
				return
		if self.nivel == "lidos":
			if keyCode == wx.WXK_PAGEUP and no_modifiers:
				self.paginaLidosAnterior()
				return
			if keyCode == wx.WXK_PAGEDOWN and no_modifiers:
				self.paginaLidosProxima()
				return

		event.Skip()

	def onChar(self, event):
		keyCode = event.GetKeyCode()
		ctrl = event.ControlDown()
		shift = event.ShiftDown()
		alt = event.AltDown()

		focused_obj = wx.Window.FindFocus()
		is_interactive = isinstance(focused_obj, (wx.Button, wx.TextCtrl, wx.CheckBox, wx.ComboBox, wx.SearchCtrl))

		if keyCode == wx.WXK_ESCAPE:
			self.voltar()
			return
		if keyCode == wx.WXK_F1:
			self.mostrarAjudaRapida()
			return
		if keyCode == wx.WXK_F5:
			self.irParaNumero()
			return

		if keyCode in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
			if is_interactive:
				event.Skip()
				return
			self.abrir()
			return

		if keyCode == wx.WXK_SPACE:
			if is_interactive:
				event.Skip()
				return
			self._toggleMarkCurrentItem()
			return

		if ctrl and not shift and not alt and keyCode == ord('A'):
			self._markAllCurrent()
			return
		if ctrl and not shift and not alt and keyCode == ord('Z'):
			self._clearMarks_global()
			return
		if ctrl and not shift and not alt and keyCode == ord('E'):
			self.abrirEditorTexto()
			return
		if ctrl and shift and not alt and keyCode == ord('C'):
			self._push_navigation_state()
			self._compararVersiculoSelecionado()
			return
		if ctrl and not shift and not alt and keyCode == ord('C'):
			self._copyMarkedOrSelected()
			return
		if ctrl and not shift and not alt and keyCode == ord('I'):
			self.mostrarLivros()
			return
		if ctrl and not shift and not alt and keyCode == ord('L'):
			self._toggleLeitura()
			return

		if keyCode == wx.WXK_LEFT and not alt and not ctrl and not shift and self.nivel == "versiculos":
			if self.capitulos and self.capituloAtual == self.capitulos[0]:
				wx.CallAfter(self.livroAnterior)
			else:
				wx.CallAfter(self.capituloAnterior)
			return
		if keyCode == wx.WXK_RIGHT and not alt and not ctrl and not shift and self.nivel == "versiculos":
			if self.capitulos and self.capituloAtual == self.capitulos[-1]:
				wx.CallAfter(self.proximoLivro)
			else:
				wx.CallAfter(self.proximoCapitulo)
			return

		# Fora da lista de versículos, as setas esquerda/direita não têm
		# função no programa. Sem este bloqueio, o Windows aplica o
		# comportamento padrão de listas de coluna única, onde elas movem
		# a seleção igual às setas cima/baixo — o que confunde, porque dá
		# a impressão de que estão "folheando" livros ou capítulos.
		if keyCode in (wx.WXK_LEFT, wx.WXK_RIGHT) and not alt and not ctrl and not shift:
			if not is_interactive:
				return

		if ctrl and not shift and not alt and keyCode == ord('N'):
			self.adicionarNota()
			return
		if ctrl and not shift and not alt and keyCode == wx.WXK_DELETE:
			self.removerNota()
			return
		if ctrl and not shift and not alt and keyCode == ord('P'):
			self.buscar()
			return
		if ctrl and not shift and not alt and keyCode == ord('R'):
			self.irParaReferencia()
			return
		if ctrl and shift and not alt and keyCode == ord('F'):
			self._navToFavoritos()
			return
		if ctrl and not shift and not alt and keyCode == ord('F'):
			self.adicionarFavoritoAtual()
			return
		if ctrl and not shift and not alt and keyCode == ord('G'):
			self.abrirGerenciadorBiblias()
			return
		if ctrl and not shift and not alt and keyCode == ord('D'):
			self.abrirDevocional()
			return
		if ctrl and not shift and not alt and keyCode == ord('B'):
			self.abrirDialogoBackup(None)
			return
		if ctrl and not shift and not alt and keyCode == ord('M'):
			self.toggleMarcarCapituloLido()
			return
		if ctrl and shift and not alt and keyCode == ord('M'):
			self._navToLidos()
			return
		if ctrl and shift and not alt and keyCode == ord('P'):
			self.abrirPlano()
			return
		if ctrl and not shift and not alt and keyCode == ord('T'):
			self._alternarVersaoCiclico()
			return
		if ctrl and not alt and (keyCode == wx.WXK_ADD or keyCode == ord('+') or keyCode == wx.WXK_NUMPAD_ADD):
			self._ajustarFonte(1)
			return
		if ctrl and not alt and (keyCode == wx.WXK_SUBTRACT or keyCode == ord('-') or keyCode == wx.WXK_NUMPAD_SUBTRACT):
			self._ajustarFonte(-1)
			return
		event.Skip()

	def _alternarVersaoCiclico(self):
		try:
			nomes = self.bibleManager.listar_nomes()
			if not nomes:
				self.anunciar("Nenhuma versão disponível.")
				return
			if self.versaoAtual not in nomes:
				nova = nomes[0]
			else:
				idx = nomes.index(self.versaoAtual)
				nova = nomes[(idx + 1) % len(nomes)]

			biblia = self.bibleManager.carregar(nova)
			nm = NotesManager(nova)
			self.biblia = biblia
			self.notas = nm.all()
			self.notesManager = nm
			self.versaoAtual = nova
			self._buildNotesIndex()

			if self.livroAtual and self.capituloAtual:
				self.mostrarVersiculos(self.livroAtual, self.capituloAtual)
				self.anunciar(
					f"Versão alterada para {nova}, mantendo "
					f"{NOMES_LIVROS.get(self.livroAtual, self.livroAtual)} capítulo {self.capituloAtual}"
				)
			else:
				self.mostrarLivros()
				self.anunciar(f"Versão alterada para {nova}")
		except Exception as e:
			self.anunciar(f"Erro ao alternar versão: {e}")

	def _onListSelectionChanged(self, event):
		if self.nivel == "versiculos":
			idx = self.lista.GetSelection()
			numVersos = len(self._versosLista)
			isNotaSelecionada = False
			if idx != wx.NOT_FOUND:
				if self._temHeaderNotas and idx >= (numVersos + 1):
					notaIndexBase = numVersos + 1
					notaIdx = idx - notaIndexBase
					isNotaSelecionada = 0 <= notaIdx < len(self._notasLista)
				elif not self._temHeaderNotas and idx >= numVersos:
					isNotaSelecionada = False
			if isNotaSelecionada and self._notasLista:
				try:
					self.btnRemoverNota.Enable()
				except Exception:
					pass
			else:
				try:
					self.btnRemoverNota.Disable()
				except Exception:
					pass

			if idx != wx.NOT_FOUND and idx < numVersos:
				v = self._versosLista[idx]
				try:
					self._atualizarContexto(versiculo=v.get('versiculo'))
					novoTexto = f"{v['versiculo']}: {v['texto']}"
					self._pendingTxtVerso = novoTexto
					if self._txtUpdateTimer.IsRunning():
						self._txtUpdateTimer.Stop()
					self._txtUpdateTimer.Start(80, oneShot=True)
					if not self.leituraAtiva:
						self.leituraIndice = idx
				except Exception:
					pass

		elif self.nivel == "capitulos":
			idx = self.lista.GetSelection()
			if idx != wx.NOT_FOUND and idx < len(self.capitulos):
				try:
					capitulo = self.capitulos[idx]
					if self.readManager.is_read(self.livroAtual, capitulo):
						self._bipDiscreto()
				except Exception:
					pass

		elif self.nivel in ("busca", "favoritos", "lidos"):
			idx = self.lista.GetSelection()
			if idx != wx.NOT_FOUND:
				try:
					novoTexto = self._strip_prefix(self.lista.GetString(idx))
					self._pendingTxtVerso = novoTexto
					if self._txtUpdateTimer.IsRunning():
						self._txtUpdateTimer.Stop()
					self._txtUpdateTimer.Start(80, oneShot=True)
				except Exception:
					pass
		event.Skip()

	def _compararVersiculoSelecionado(self):
		self._pararLeituraSeAtiva()
		if self.nivel != "versiculos":
			if ui:
				ui.message("Abra um capítulo e selecione um versículo para comparar.")
			return
		idx = self.lista.GetSelection()
		numVersos = len(self._versosLista)
		if idx == wx.NOT_FOUND or idx >= numVersos:
			if ui:
				ui.message("Selecione um versículo para comparar.")
			return
		verso = self._versosLista[idx]
		livro = self.livroAtual
		cap = self.capituloAtual
		vers = verso["versiculo"]

		dlg = wx.Dialog(self, title="Comparar versículo entre versões", style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		vbox = wx.BoxSizer(wx.VERTICAL)

		info = wx.StaticText(dlg, label=f"Selecione até 10 versões para comparar {NOMES_LIVROS.get(livro, livro)} {cap}:{vers}")
		vbox.Add(info, 0, wx.ALL, 8)

		todas = self.bibleManager.listar_nomes()
		if self.versaoAtual in todas:
			todas = [self.versaoAtual] + [n for n in todas if n != self.versaoAtual]
		clb = wx.CheckListBox(dlg, choices=todas, style=wx.LB_SINGLE, name="Lista de versões")

		vbox.Add(clb, 1, wx.EXPAND | wx.ALL, 8)

		if todas:
			clb.Check(0, True)

		hbox = wx.BoxSizer(wx.HORIZONTAL)
		btnOK = wx.Button(dlg, wx.ID_OK, "Comparar")
		btnCancel = wx.Button(dlg, wx.ID_CANCEL, "Cancelar")
		hbox.Add(btnOK, 0, wx.ALL, 5)
		hbox.Add(btnCancel, 0, wx.ALL, 5)
		vbox.Add(hbox, 0, wx.ALIGN_RIGHT | wx.ALL, 5)

		dlg.SetSizerAndFit(vbox)
		dlg.CenterOnParent()
		self._bind_global_shortcuts_to_dialog(dlg)

		def onCheck(evt):
			idxEvt = evt.GetInt()
			marcados = [i for i in range(clb.GetCount()) if clb.IsChecked(i)]
			if len(marcados) > 10:
				clb.Check(idxEvt, False)
				if ui:
					ui.message("Limite de seleção atingido.")
				evt.Skip()
				return

			try:
				estado = "Marcada" if clb.IsChecked(idxEvt) else "Desmarcada"
				if ui:
					ui.message(estado)
			except Exception:
				pass
			evt.Skip()
		clb.Bind(wx.EVT_CHECKLISTBOX, onCheck)

		def onSelectionChanged(evt):
			try:
				sel = clb.GetSelection()
				if sel != wx.NOT_FOUND:
					estado = "Marcada" if clb.IsChecked(sel) else "Desmarcada"
					wx.CallLater(100, lambda: self.anunciar(estado))
			except Exception:
				pass
			evt.Skip()
		try:
			clb.Bind(wx.EVT_LISTBOX, onSelectionChanged)
		except Exception:
			pass

		def _clbCharHook(e):
			if e.GetKeyCode() == wx.WXK_F1:
				try:
					self.mostrarAjudaRapida()
				except Exception:
					pass
				return
			e.Skip()
		try:
			clb.Bind(wx.EVT_CHAR_HOOK, _clbCharHook)
		except Exception:
			pass

		if dlg.ShowModal() == wx.ID_OK:
			selecionadas = [todas[i] for i in range(clb.GetCount()) if clb.IsChecked(i)]
			if not selecionadas:
				selecionadas = [self.versaoAtual]
			compEntries = []

			def safe_compare(a, b):
				return str(a).strip().lower() == str(b).strip().lower()

			if ui:
				ui.message("Comparando versões, aguarde...")
			for versao in selecionadas:
				try:
					bib_tree = self.bibleManager.bible_tree if versao == self.versaoAtual else None
					texto = None
					if bib_tree is not None:
						versos_cap = bib_tree.get(livro, {}).get(cap, [])
						for v in versos_cap:
							if safe_compare(v.get("versiculo"), vers):
								texto = v.get("texto")
								break
					else:
						bib = self.bibleManager.carregar_para_leitura(versao)
						for v in bib:
							if (safe_compare(v.get("livro"), livro) or
							(v.get("livro", "").strip().lower() == NOMES_LIVROS.get(livro, "").lower())) and safe_compare(v.get("capitulo"), cap) and safe_compare(v.get("versiculo"), vers):
								texto = v.get("texto")
								break
					compEntries.append({"versao": versao, "texto": texto})
				except Exception:
					compEntries.append({"versao": versao, "texto": None})

			def linha_visivel(entry, marcado=False):
				prefix = "✓ " if marcado else ""
				if entry["texto"] is None:
					return f"{prefix}(não encontrado nesta versão) — {entry['versao']}"
				return f"{prefix}{entry['texto']} — {entry['versao']}"

			selecionados_indices = set()
			linhas = [linha_visivel(e, False) for e in compEntries]

			resDlg = wx.Dialog(self, title=f"Comparação — {NOMES_LIVROS.get(livro, livro)} {cap}:{vers}", style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
			rb = wx.BoxSizer(wx.VERTICAL)
			tip = wx.StaticText(resDlg, label="Dica: Enter abre a versão; Espaço marca/desmarca; Ctrl+A marca todos; Ctrl+Z limpa; Ctrl+C copia os marcados.")
			rb.Add(tip, 0, wx.ALL, 6)
			lb = wx.ListBox(resDlg, choices=linhas, style=wx.LB_SINGLE, name="Versículos comparados")

			rb.Add(lb, 1, wx.EXPAND | wx.ALL, 8)
			btnClose = wx.Button(resDlg, wx.ID_CLOSE, "Fechar")
			rb.Add(btnClose, 0, wx.ALIGN_RIGHT | wx.ALL, 8)
			resDlg.SetSizerAndFit(rb)
			self._bind_global_shortcuts_to_dialog(resDlg)
			btnClose.Bind(wx.EVT_BUTTON, lambda e: resDlg.Close())
			resDlg.CenterOnParent()

			def refresh_lines():
				try:
					lb.Freeze()
				except Exception:
					pass
				try:
					for i in range(lb.GetCount()):
						lb.SetString(i, linha_visivel(compEntries[i], i in selecionados_indices))
				except Exception:
					pass
				finally:
					try:
						lb.Thaw()
					except Exception:
						pass

			def _abrirVersaoEscolhida():
				sel = lb.GetSelection()
				if sel == wx.NOT_FOUND or sel >= len(compEntries):
					return
				versaoEscolhida = compEntries[sel]["versao"]
				try:
					biblia = self.bibleManager.carregar(versaoEscolhida)
					nm = NotesManager(versaoEscolhida)
					self.biblia = biblia
					self.notas = nm.all()
					self.notesManager = nm
					self.versaoAtual = versaoEscolhida
					self._buildNotesIndex()
					self.mostrarVersiculos(livro, cap)
					try:
						pos = [v["versiculo"] for v in self.bibleManager.indexPorLivro[livro] if v["capitulo"] == cap].index(vers)
						self.lista.SetSelection(pos)
						self.lista.SetFocus()
						nomeLivro = NOMES_LIVROS.get(livro, livro)
						self.anunciar(f"Versão atual: {versaoEscolhida}. {nomeLivro} capítulo {cap}")
						textoLinha = self.lista.GetString(pos)
						self.anunciar(textoLinha)
					except Exception:
						nomeLivro = NOMES_LIVROS.get(livro, livro)
						self.anunciar(f"Versão atual: {versaoEscolhida}. {nomeLivro} capítulo {cap}. Versículo {vers} não encontrado nesta versão.")
					resDlg.Close()
				except Exception as e:
					wx.MessageBox(f"Falha ao abrir versão '{versaoEscolhida}': {e}", "Erro", wx.OK | wx.ICON_ERROR)

			lb.Bind(wx.EVT_LISTBOX_DCLICK, lambda e: _abrirVersaoEscolhida())

			def _resCharHook(e):
				nonlocal selecionados_indices
				code = e.GetKeyCode()
				ctrl = e.ControlDown()
				alt = e.AltDown()
				shift = e.ShiftDown()

				focused = wx.Window.FindFocus()
				if isinstance(focused, wx.Button):
					e.Skip()
					return

				if code in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
					_abrirVersaoEscolhida()
					return

				if code == wx.WXK_SPACE:
					sel = lb.GetSelection()
					if sel != wx.NOT_FOUND:
						if sel in selecionados_indices:
							selecionados_indices.remove(sel)
							if ui:
								ui.message("Item desmarcado")
						else:
							selecionados_indices.add(sel)
							if ui:
								ui.message("Item marcado")
						refresh_lines()
						try:
							lb.SetSelection(sel)
						except Exception:
							pass
					return

				if ctrl and not alt and not shift and code == ord('A'):
					selecionados_indices = set(range(len(compEntries)))
					refresh_lines()
					if ui:
						ui.message("Todos os itens foram marcados")
					return

				if ctrl and not alt and not shift and code == ord('Z'):
					selecionados_indices = set()
					refresh_lines()
					if ui:
						ui.message("Seleção limpa")
					return

				if ctrl and not alt and not shift and code == ord('C'):
					indices_para_copiar = list(selecionados_indices)
					if not indices_para_copiar:
						sel = lb.GetSelection()
						if sel != wx.NOT_FOUND:
							indices_para_copiar = [sel]
					entradas = []
					for i in indices_para_copiar:
						if 0 <= i < len(compEntries):
							ent = compEntries[i]
							if ent["texto"] is not None:
								entradas.append(ent)
					if not entradas:
						if ui:
							ui.message("Nenhum versículo válido para copiar.")
						return
					referencia = f"{NOMES_LIVROS.get(livro, livro)} {cap}:{vers}"
					linhas_copy = [f"{ent['texto']} - {referencia} - {ent['versao']}" for ent in entradas]
					textoCopiar = "\n".join(linhas_copy)
					self._copyTextAsync(textoCopiar, onDone=lambda: ui.message(f"Copiado {len(linhas_copy)} item(s)."))
					return

				if code == wx.WXK_F1:
					try:
						self.mostrarAjudaRapida()
					except Exception:
						pass
					return

				e.Skip()

			try:
				resDlg.Bind(wx.EVT_CHAR_HOOK, _resCharHook)
			except Exception:
				pass

			resDlg.ShowModal()
			resDlg.Destroy()

		dlg.Destroy()

	def _updateButtonsForLevel(self):
		self.btnAnterior.Disable()
		self.btnProximo.Disable()
		self.btnCopiar.Enable()
		self.btnAdicionarNota.Disable()
		self.btnRemoverNota.Disable()
		self.btnPagAnterior.Disable()
		self.btnPagProxima.Disable()
		self.btnLimparBusca.Disable()
		self.btnBuscar.Enable()
		self.btnFavoritos.Enable()

		self._updateVisibleButtons([
			self.btnBuscar, self.btnFavoritos
		])

	def _ordenarBotoesPlano(self):
		"""Ordem de Tab só na leitura do plano: Próximo, Capítulo
		anterior, Copiar seleção, Adicionar nota."""
		try:
			self.btnProximo.MoveAfterInTabOrder(self._listaBox)
			self.btnAnterior.MoveAfterInTabOrder(self.btnProximo)
			self.btnCopiar.MoveAfterInTabOrder(self.btnAnterior)
			self.btnAdicionarNota.MoveAfterInTabOrder(self.btnCopiar)
		except Exception:
			pass

	def _restaurarOrdemBotoes(self):
		"""Volta a ordem de Tab dos botões para a ordem de criação
		(Copiar, Adicionar nota, Remover nota, Capítulo anterior,
		Marcar como lido, Próximo Capítulo)."""
		try:
			self.btnAdicionarNota.MoveAfterInTabOrder(self.btnCopiar)
			self.btnRemoverNota.MoveAfterInTabOrder(self.btnAdicionarNota)
			self.btnAnterior.MoveAfterInTabOrder(self.btnRemoverNota)
			self.btnMarcarLido.MoveAfterInTabOrder(self.btnAnterior)
			self.btnProximo.MoveAfterInTabOrder(self.btnMarcarLido)
		except Exception:
			pass

	def _updateButtonsForChapter(self):
		idx = self.capitulos.index(self.capituloAtual) if (self.capitulos and self.capituloAtual in self.capitulos) else -1
		livrosSiglas = [s for s in NOMES_LIVROS if self.bibleManager.bible_tree.get(s)]
		idxLivro = livrosSiglas.index(self.livroAtual) if self.livroAtual in livrosSiglas else -1
		primeiroCapitulo = (idx == 0)
		ultimoCapitulo = (idx == -1 or idx == len(self.capitulos) - 1)
		temLivroAnterior = (idxLivro > 0)
		temProximoLivro = (idxLivro != -1 and idxLivro < len(livrosSiglas) - 1)

		if idx > 0:
			self.btnAnterior.Enable()
		else:
			self.btnAnterior.Disable()
		if idx != -1 and idx < len(self.capitulos) - 1:
			self.btnProximo.Enable()
		else:
			self.btnProximo.Disable()
		if getattr(self, "_leituraDoPlano", False):
			# Plano: só 4 botões, nesta ordem — "Próximo",
			# "Capítulo anterior", "Copiar seleção", "Adicionar
			# nota". Fora do plano, a tela do capítulo não muda.
			self.btnProximo.SetLabel("Próximo")
			self.btnProximo.Enable()
			self.btnCopiar.Enable()
			self.btnAdicionarNota.Enable()
			self.btnRemoverNota.Disable()
			self.btnMarcarLido.Disable()
			self.btnPagAnterior.Disable()
			self.btnPagProxima.Disable()
			self.btnLimparBusca.Disable()
			self.btnBuscar.Disable()
			self.btnFavoritos.Disable()
			self.btnLivroAnterior.Disable()
			self.btnProximoLivro.Disable()
			# "Capítulo anterior" só fica ativo se houver um
			# capítulo anterior dentro do mesmo dia do plano.
			try:
				dia = self.planoDiaAtual or self.planManager.dia_do_capitulo(self.livroAtual, self.capituloAtual)
				leituras = self.planManager.dia(dia) if dia else []
				indice = next((i for i, (sg, cp) in enumerate(leituras) if sg == self.livroAtual and cp == self.capituloAtual), None)
			except Exception:
				indice = None
			if indice:
				self.btnAnterior.Enable()
			else:
				self.btnAnterior.Disable()
			self._updateVisibleButtons([
				self.btnProximo, self.btnAnterior,
				self.btnCopiar, self.btnAdicionarNota,
			])
			self._ordenarBotoesPlano()
			return
		self.btnProximo.SetLabel("Próximo Capítulo")
		self._restaurarOrdemBotoes()
		self.btnCopiar.Enable()
		self.btnAdicionarNota.Enable()
		self.btnRemoverNota.Disable()
		self.btnPagAnterior.Disable()
		self.btnPagProxima.Disable()
		self.btnLimparBusca.Disable()
		self.btnBuscar.Enable()
		self.btnFavoritos.Enable()

		botoesVisiveis = [
			self.btnCopiar, self.btnAdicionarNota, self.btnRemoverNota,
			self.btnMarcarLido, self.btnAnterior, self.btnProximo,
		]
		if primeiroCapitulo and temLivroAnterior:
			botoesVisiveis.append(self.btnLivroAnterior)
		if ultimoCapitulo and temProximoLivro:
			botoesVisiveis.append(self.btnProximoLivro)
		self._updateVisibleButtons(botoesVisiveis)

	def _updateButtonsForSearch(self):
		self.btnAnterior.Disable()
		self.btnProximo.Disable()
		self.btnCopiar.Enable()
		self.btnAdicionarNota.Disable()
		self.btnRemoverNota.Disable()
		self.btnMarcarLido.Disable()
		self.btnLimparBusca.Enable()
		totalPaginas = (len(self.resultadosBusca) - 1) // self.itensPorPagina if self.resultadosBusca else 0
		if self.paginaAtual > 0:
			self.btnPagAnterior.Enable()
		else:
			self.btnPagAnterior.Disable()
		if self.paginaAtual < totalPaginas:
			self.btnPagProxima.Enable()
		else:
			self.btnPagProxima.Disable()
		self.btnBuscar.Enable()
		self.btnFavoritos.Enable()

		self._updateVisibleButtons([
			self.btnCopiar, self.btnPagAnterior, self.btnPagProxima, self.btnLimparBusca
		])

	def _updateButtonsForFavorites(self):
		self.btnAnterior.Disable()
		self.btnProximo.Disable()
		self.btnCopiar.Enable()
		self.btnAdicionarNota.Disable()
		self.btnRemoverNota.Disable()
		self.btnMarcarLido.Disable()
		totalPaginas = (len(self.favoritos) - 1) // self.favItensPorPagina if self.favoritos else 0
		if self.favPaginaAtual > 0:
			self.btnPagAnterior.Enable()
		else:
			self.btnPagAnterior.Disable()
		if self.favPaginaAtual < totalPaginas:
			self.btnPagProxima.Enable()
		else:
			self.btnPagProxima.Disable()
		self.btnLimparBusca.Disable()
		self.btnBuscar.Enable()
		self.btnFavoritos.Enable()

		self._updateVisibleButtons([
			self.btnCopiar, self.btnPagAnterior, self.btnPagProxima
		])

	def _updateButtonsForLidos(self):
		self.btnAnterior.Disable()
		self.btnProximo.Disable()
		self.btnCopiar.Disable()
		self.btnAdicionarNota.Disable()
		self.btnRemoverNota.Disable()
		totalPaginas = (len(self.lidosLista) - 1) // self.lidosItensPorPagina if self.lidosLista else 0
		if self.lidosPaginaAtual > 0:
			self.btnPagAnterior.Enable()
		else:
			self.btnPagAnterior.Disable()
		if self.lidosPaginaAtual < totalPaginas:
			self.btnPagProxima.Enable()
		else:
			self.btnPagProxima.Disable()
		self.btnLimparBusca.Disable()
		self.btnBuscar.Enable()
		self.btnFavoritos.Enable()

		self._updateVisibleButtons([
			self.btnPagAnterior, self.btnPagProxima
		])

	def abrirGerenciadorBiblias(self):
		self._pararLeituraSeAtiva()
		dlg = wx.Dialog(self, title="Gerenciar Bíblias" + (f" – {self.versaoAtual}" if self.versaoAtual else ""), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		vbox = wx.BoxSizer(wx.VERTICAL)

		lbl = wx.StaticText(dlg, label="Versões disponíveis:")
		lst = wx.ListBox(dlg, choices=self.bibleManager.listar_nomes(), style=wx.LB_SINGLE, name="Lista de versões")
		vbox.Add(lbl, 0, wx.ALL, 5)
		vbox.Add(lst, 1, wx.EXPAND | wx.ALL, 5)

		hbox = wx.BoxSizer(wx.HORIZONTAL)
		btnImportar = wx.Button(dlg, label="Importar JSON...")
		btnRemover = wx.Button(dlg, label="Remover versão")
		btnTornarPadrao = wx.Button(dlg, label="Tornar padrão")
		btnFechar = wx.Button(dlg, wx.ID_CLOSE, "Fechar")
		hbox.Add(btnImportar, 0, wx.ALL, 5)
		hbox.Add(btnRemover, 0, wx.ALL, 5)
		hbox.Add(btnTornarPadrao, 0, wx.ALL, 5)
		hbox.AddStretchSpacer()
		hbox.Add(btnFechar, 0, wx.ALL, 5)
		vbox.Add(hbox, 0, wx.EXPAND | wx.ALL, 5)

		dlg.SetSizerAndFit(vbox)
		dlg.CenterOnParent()
		self._bind_global_shortcuts_to_dialog(dlg)

		def refreshList():
			lst.Clear()
			nomes = self.bibleManager.listar_nomes()
			if nomes:
				lst.AppendItems(nomes)
			if self.versaoAtual in nomes:
				lst.SetSelection(nomes.index(self.versaoAtual))

		def onImportar(e):
			fd = wx.FileDialog(dlg, "Escolha um arquivo de Bíblia (.json)", wildcard="JSON (*.json)|*.json",
				style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
			self._bind_global_shortcuts_to_dialog(fd)
			if fd.ShowModal() == wx.ID_OK:
				origem = fd.GetPath()
				try:
					self.bibleManager.adicionar_arquivo_json(origem)
					refreshList()
					if ui:
						ui.message("Bíblia importada com sucesso.")
					if not self.versaoAtual:
						nomes = self.bibleManager.listar_nomes()
						if nomes:
							versao_nova = nomes[0]
							try:
								biblia = self.bibleManager.carregar(versao_nova)
								nm = NotesManager(versao_nova)
								self.biblia = biblia
								self.notas = nm.all()
								self.notesManager = nm
								self.versaoAtual = versao_nova
								self.configManager.set_version(versao_nova)
								self._buildNotesIndex()
								self.mostrarLivros()
								dlg.Close()
								if ui:
									ui.message(f"Versão {versao_nova} carregada. Selecione um livro.")
							except Exception as err2:
								wx.MessageBox(f"Bíblia importada, mas houve erro ao carregar: {err2}", "Aviso", wx.OK | wx.ICON_WARNING)
				except Exception as err:
					wx.MessageBox(f"Falha ao importar: {err}", "Erro", wx.OK | wx.ICON_ERROR)
			fd.Destroy()

		def onRemover(e):
			idx = lst.GetSelection()
			if idx == wx.NOT_FOUND:
				wx.MessageBox("Selecione uma versão para remover.", "Aviso", wx.OK | wx.ICON_INFORMATION)
				return
			versao = lst.GetString(idx)
			if versao == self.versaoAtual:
				wx.MessageBox("Não é possível remover a versão atualmente carregada.", "Aviso", wx.OK | wx.ICON_WARNING)
				return
			if wx.MessageBox(f"Remover a versão '{versao}'?", "Confirmar", wx.YES_NO | wx.ICON_QUESTION) == wx.YES:
				try:
					self.bibleManager.remover_versao(versao)
					refreshList()
					if ui:
						ui.message("Versão removida.")
				except Exception as err:
					wx.MessageBox(f"Falha ao remover: {err}", "Erro", wx.OK | wx.ICON_ERROR)

		def onTornarPadrao(e):
			idx = lst.GetSelection()
			if idx == wx.NOT_FOUND:
				wx.MessageBox("Selecione uma versão para tornar padrão.", "Aviso", wx.OK | wx.ICON_INFORMATION)
				return
			versao = lst.GetString(idx)
			try:
				# Carrega ANTES de gravar como padrão: se a Bíblia estiver
				# danificada, a escolha não fica salva e o Open Bible não
				# tenta abrir uma versão quebrada na próxima vez.
				biblia = self.bibleManager.carregar(versao)
				self.configManager.set_version(versao)
				nm = NotesManager(versao)
				self.biblia = biblia
				self.notas = nm.all()
				self.notesManager = nm
				self.versaoAtual = versao
				self._buildNotesIndex()
				self._ultimoLivroSelecionado = None
				self._ultimoCapituloSelecionado = None
				self.mostrarLivros()
				if ui:
					ui.message(f"Versão atual: {versao}")
				dlg.Close()
			except Exception as err:
				wx.MessageBox(f"Falha ao carregar versão: {err}", "Erro", wx.OK | wx.ICON_ERROR)

		btnImportar.Bind(wx.EVT_BUTTON, onImportar)
		btnRemover.Bind(wx.EVT_BUTTON, onRemover)
		btnTornarPadrao.Bind(wx.EVT_BUTTON, onTornarPadrao)
		btnFechar.Bind(wx.EVT_BUTTON, lambda e: dlg.Close())

		refreshList()
		dlg.ShowModal()
		dlg.Destroy()

class GlobalPlugin(globalPluginHandler.GlobalPlugin):
	def __init__(self):
		super().__init__()
		self._frame = None
		self.menuItem = None
		self._lembreteTimer = None

		if gui and hasattr(gui, "mainFrame") and hasattr(gui.mainFrame, "sysTrayIcon"):
			try:
				if hasattr(gui.mainFrame.sysTrayIcon, "toolsMenu"):
					self.menuItem = gui.mainFrame.sysTrayIcon.toolsMenu.Append(wx.ID_ANY, "Open Bible", "Abre o leitor da Bíblia")
					gui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, self.onMenuAbrir, self.menuItem)
			except Exception:
				pass

		cm = ConfigManager()
		if cm.get_speak_on_startup():
			wx.CallLater(1500, self._speakRandomFavorite)

		self._iniciarTimerLembretePlano()

	def _iniciarTimerLembretePlano(self):
		"""Verifica os lembretes do plano a cada 10 segundos: um
		wx.Timer leve, preso à janela principal do NVDA, parado
		quando o complemento termina. Na carga, verifica também se
		algum horário de hoje já passou (o computador pode ter
		ligado depois da hora, ou o NVDA ter aberto depois dela).
		O intervalo é de 10 segundos (e não de 1 minuto) para o
		aviso chegar no máximo uns 10 segundos depois da hora
		marcada — a verificação em si só compara duas strings de
		hora e o estado do dia, então continua leve. A verificação
		da carga (10 segundos depois de abrir o NVDA) ignora o
		registro de já avisado hoje: se um horário já passou e o
		dia não está concluído, avisa na abertura mesmo que esse
		horário já tenha tocado hoje — o aviso da carga é
		registrado, então o timer não repete ele."""
		try:
			if not (gui and hasattr(gui, "mainFrame") and gui.mainFrame):
				return
			self._lembreteTimer = wx.Timer(gui.mainFrame)
			gui.mainFrame.Bind(wx.EVT_TIMER, self._onLembreteTick, self._lembreteTimer)
			self._lembreteTimer.Start(10000)
			wx.CallLater(10000, self._verificarLembretePlano, True)
		except Exception:
			self._lembreteTimer = None

	def _onLembreteTick(self, event):
		self._verificarLembretePlano()

	def _verificarLembretePlano(self, na_carga=False):
		"""Se algum lembrete do plano está devido (caixa marcada,
		horário de hoje já passou, dia a ler é o de hoje e ainda
		não está concluído, ainda não avisado hoje), mostra a
		notificação do Windows e
		anuncia no NVDA, e marca o horário como avisado hoje. Lê
		o progresso do disco a cada vez, para pegar mudanças
		feitas na tela do plano sem precisar reiniciar o NVDA.
		Com na_carga=True (a verificação única, 10 segundos depois
		de abrir o NVDA), o registro de já avisado hoje é
		ignorado: avisa na abertura mesmo que o horário já tenha
		tocado hoje. O aviso da carga também é registrado, então
		o timer não repete ele depois. Depois do aviso inicial,
		se a repetição (30 ou 60 minutos) estiver marcada e o dia
		ainda não estiver concluído, o aviso volta a cada 30 ou
		60 minutos, um intervalo depois do último aviso do dia —
		para o leitor ser lembrado mesmo sem reiniciar o NVDA."""
		try:
			pm = PlanManager(ReadChaptersManager())
		except Exception:
			return
		try:
			if not pm.foi_iniciado() or not pm.dias:
				return
			# O dia a avisar é o dia efetivo: o dia atual, ou o
			# próximo pendente quando o dia atual já foi concluído
			# (por exemplo, depois de apertar só "Concluir" no
			# diálogo do dia). Sem dia pendente — plano todo lido
			# — não há o que avisar.
			dia = pm.dia_efetivo_atual()
			if dia is None:
				return
			# O aviso é da leitura "de hoje": só avisa o dia cuja
			# data é hoje — nunca um dia futuro (por exemplo,
			# depois de concluir o dia 360 no dia 26, o dia
			# efetivo é o 361, de 27 de dezembro) e nunca um dia
			# atrasado: o dia atrasado é assunto do botão de
			# situação ("N dias perdidos"), não do lembrete.
			if pm.data_do_dia(dia) != datetime.date.today():
				return
			agora = datetime.datetime.now().strftime("%H:%M")
			hoje = datetime.date.today().isoformat()
			hora1, ativo1, hora2, ativo2 = pm.get_lembretes()
			concluido = pm.dia_concluido(dia)
			devidos = _lembretes_devidos(hora1, ativo1, hora2, ativo2, agora, hoje,
				pm.lembrete_notificado_hoje(), concluido, ignorar_notificado=na_carga)
			avisou = False
			for horario in devidos:
				self._notificarLembretePlano(dia)
				pm.registrar_lembrete_notificado(horario)
				pm.registrar_ultimo_aviso_lembrete(agora)
				avisou = True
			if not avisou:
				# Repetição: algum horário já passou hoje e o dia
				# ainda não está concluído — avisa de novo um
				# intervalo (30 ou 60 minutos) depois do último
				# aviso do dia, e para quando o dia for concluído.
				rep30, rep60 = pm.get_repeticao()
				algum_passou = any(a and h and h <= agora for h, a in ((hora1, ativo1), (hora2, ativo2)))
				intervalo = _repeticao_devida(rep30, rep60, agora, hoje,
					pm.ultimo_aviso_lembrete(), algum_passou, concluido)
				if intervalo:
					self._notificarLembretePlano(dia)
					pm.registrar_ultimo_aviso_lembrete(agora)
					avisou = True
			if avisou and self._frame is not None:
				# A tela do plano, se estiver aberta, guardava o
				# progresso antigo em memória: atualiza ela para
				# não apagar o registro de "já avisado hoje".
				try:
					self._frame.planManager.recarregar_progresso()
				except Exception:
					pass
		except Exception:
			pass

	def _notificarLembretePlano(self, dia):
		"""Notificação do lembrete: toast do Windows e anúncio do NVDA."""
		texto = f"Hora da leitura de hoje — Dia {dia} de 365"
		try:
			notificacao = wx.adv.NotificationMessage("Open Bible — Plano de leitura", texto)
			notificacao.Show()
		except Exception:
			pass
		try:
			if ui:
				ui.message(texto)
		except Exception:
			pass

	def _speakRandomFavorite(self):
		try:
			favm = FavoritesManager()
			favoritos = favm.all()
			if not favoritos:
				return
			fav = random.choice(favoritos)
			livro_nome = NOMES_LIVROS.get(fav["livro"], fav["livro"])
			referencia = f"{livro_nome} {fav['capitulo']}:{fav['versiculo']}"
			try:
				speech.speakMessage(f"{fav['texto']} — {referencia}")
			except Exception:
				pass
		except Exception:
			pass

	def terminate(self):
		try:
			if getattr(self, "_lembreteTimer", None):
				try:
					if self._lembreteTimer.IsRunning():
						self._lembreteTimer.Stop()
				except Exception:
					pass
				try:
					if gui and hasattr(gui, "mainFrame") and gui.mainFrame:
						gui.mainFrame.Unbind(wx.EVT_TIMER, handler=self._onLembreteTick, source=self._lembreteTimer)
				except Exception:
					pass
		except Exception:
			pass
		self._lembreteTimer = None

		try:
			if self.menuItem and gui and hasattr(gui.mainFrame, "sysTrayIcon"):
				if hasattr(gui.mainFrame.sysTrayIcon, "toolsMenu"):
					gui.mainFrame.sysTrayIcon.toolsMenu.Delete(self.menuItem.GetId())
		except Exception:
			pass

		try:
			if self._frame:
				if self._frame.leituraTimer.IsRunning():
					self._frame.leituraTimer.Stop()
				for t in (getattr(self._frame, '_txtUpdateTimer', None), getattr(self._frame, '_savePositionTimer', None)):
					try:
						if t and t.IsRunning():
							t.Stop()
					except Exception:
						pass
				if self._frame.IsShown():
					self._frame.Destroy()
		except Exception:
			pass
		self._frame = None

	def onMenuAbrir(self, evt):
		self._iniciar_interface()

	def _iniciar_interface(self):
		try:
			if self._frame:
				try:
					isOk = self._frame.IsShown()
				except Exception:
					isOk = False
					try:
						self._frame.Destroy()
					except Exception:
						pass
					self._frame = None
				if isOk:
					try:
						self._frame.Raise()
						self._frame.SetFocus()
						wx.CallAfter(self._frame._ensureListFocus)
						return
					except Exception:
						try:
							self._frame.Destroy()
						except Exception:
							pass
						self._frame = None

			cm = ConfigManager()
			bm = BibleManager(PLUGIN_BASE_DIR)
			favm = FavoritesManager()

			if not bm.has_versions():
				if ui:
					ui.message("Open Bible: Nenhuma Bíblia encontrada.")

				def _mostrar_aviso_sem_biblia():
					try:
						parent = gui.mainFrame if (gui and hasattr(gui, "mainFrame")) else None
						dlg = wx.Dialog(parent, title="Open Bible \u2013 Sem B\u00edblia", style=wx.DEFAULT_DIALOG_STYLE)
						vbox = wx.BoxSizer(wx.VERTICAL)

						lbl = wx.StaticText(dlg, label=(
							"Nenhuma B\u00edblia foi encontrada na pasta do complemento.\n\n"
							"As B\u00edblias v\u00eam junto com o Open Bible. Reinstale o\n"
							"complemento, ou importe um arquivo de B\u00edblia (.json)\n"
							"pelo Gerenciador de B\u00edblias (Ctrl+G)."
						))
						vbox.Add(lbl, 0, wx.ALL, 14)

						btnOk = wx.Button(dlg, wx.ID_OK, "OK")
						btnOk.SetDefault()
						vbox.Add(btnOk, 0, wx.ALIGN_RIGHT | wx.ALL, 5)

						dlg.SetSizerAndFit(vbox)
						dlg.CenterOnScreen()
						dlg.SetEscapeId(wx.ID_OK)

						dlg.ShowModal()
						dlg.Destroy()


						self._frame = BibliaFrame([], [], bm, NotesManager(""), None, cm, favm)
						self._frame.Show()
						self._frame.Raise()
						self._frame.SetFocus()
						wx.CallAfter(self._frame._ensureListFocus)
						if ui:
							ui.message("Open Bible aberto. Use Ctrl+G para abrir o Gerenciador de B\u00edblias e importar um arquivo JSON.")
					except Exception:
						pass

				wx.CallAfter(_mostrar_aviso_sem_biblia)
				return

			# Tenta a versão padrão e, se ela não existir mais ou não abrir
			# (arquivo apagado, renomeado ou danificado), passa para a
			# próxima disponível. Antes, nesse caso o Open Bible abria com a
			# lista de livros vazia, sem explicar nada.
			nomes = bm.listar_nomes()
			versao_config = cm.get_version()
			candidatas = ([versao_config] if versao_config in nomes else []) + \
				[n for n in nomes if n != versao_config]
			versao = None
			biblia = []
			for candidata in candidatas:
				try:
					biblia = bm.carregar(candidata)
					versao = candidata
					break
				except Exception:
					continue
			if versao is None:
				versao = candidatas[0] if candidatas else ""
				if ui:
					ui.message("Open Bible: não foi possível abrir nenhuma Bíblia. Reinstale o complemento.")
			elif versao != versao_config:
				cm.set_version(versao)
				if versao_config and ui:
					wx.CallLater(2500, ui.message,
						f"A versão {versao_config} não pôde ser aberta. Abrindo {versao}.")

			nm = NotesManager(versao)
			notas = nm.all()

			self._frame = BibliaFrame(biblia, notas, bm, nm, versao, cm, favm)
			self._frame.Show()
			self._frame.Raise()
			self._frame.SetFocus()
			wx.CallAfter(self._frame._ensureListFocus)
		except Exception as e:
			wx.MessageBox(f"Erro crítico ao iniciar o Open Bible: {e}", "Erro", wx.OK | wx.ICON_ERROR)

	@script(
		description="Abrir Open Bible",
		category="Open Bible",
		gesture="kb:control+alt+b"
	)
	def script_openBible(self, gesture):
		self._iniciar_interface()
