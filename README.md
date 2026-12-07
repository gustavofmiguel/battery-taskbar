<div align="center">

# 🔋 G703 Battery

**A bateria do seu mouse, teclado e headset Logitech, sempre à vista na barra de tarefas do Windows, sem preiciar abrir o App**

![Windows 10 | 11](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4?logo=windows&logoColor=white)
![Python 3.14](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![Logitech G HUB](https://img.shields.io/badge/requer-Logitech%20G%20HUB-00B8FC)
![Sem internet](https://img.shields.io/badge/internet-n%C3%A3o%20usa-2EA44F)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/painel-dark.png">
  <img src="docs/images/painel-light.png" alt="Painel do G703 Battery aberto acima da barra de tarefas, com cartões de mouse, teclado e headset" width="456">
</picture>

[**⬇️ Baixar**](../../releases/latest) · [Como funciona](#-como-funciona) · [Instalar](#-instalar) · [Desinstalar](#-desinstalar) · [Perguntas](#-perguntas-frequentes)

</div>

---

## ✨ O que ele faz

O G HUB só mostra a bateria quando você abre a janela dele. O **G703 Battery** coloca um anel
discreto ao lado do relógio, que enche conforme a carga e só muda de cor quando precisa da
sua atenção.

- 🎯 **Bateria num relance:** um anel por dispositivo, com a porcentagem ao lado.
- 🖱️ **Vários periféricos:** mouse, teclado e headset Logitech sem fio aparecem juntos.
- 🔔 **Avisos na hora certa:** uma notificação quando a bateria fica abaixo de 20% e outra
  quando termina de carregar.
- 📋 **Painel com detalhes:** clique no widget para ver a autonomia restante, o DPI e as opções.
- 💡 **Luz do mouse:** apague e reacenda a iluminação com um clique. O brilho anterior volta.
- 🎮 **Fica fora do caminho:** some sozinho em jogos, vídeos e qualquer app em tela cheia.
- 🌗 **Tema claro e escuro:** segue o tema do Windows automaticamente.

## 🎨 Como funciona

A cor do anel só muda quando importa:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/estados-dark.png">
  <img src="docs/images/estados-light.png" alt="Cinco estados do widget: verde, âmbar, vermelho, azul carregando e tracejado desconectado" width="422">
</picture>

| Anel | Quando aparece |
|---|---|
| 🟢 **Verde** | Tudo certo, 40% ou mais |
| 🟠 **Âmbar** | Abaixo de 40% |
| 🔴 **Vermelho** | Abaixo de 20%: hora de carregar |
| 🔵 **Azul com raio** | Carregando |
| ◌ **Tracejado com "–"** | Dispositivo desligado, fora de alcance ou G HUB fechado |

**Usando:**

| Ação | Resultado |
|---|---|
| Passar o mouse por cima | Dica com os detalhes: *"G703 — 38% · Carregando · ~14 h · 900 DPI"* |
| Clique | Abre o painel com um cartão por dispositivo e as opções |
| Clique direito | *Iniciar com o Windows* e *Sair* |

## 📦 Instalar

### Antes de começar

- **Windows 10 ou 11**, com a barra de tarefas embaixo (o padrão).
- **[Logitech G HUB](https://www.logitechg.com/innovation/g-hub.html)** instalado. Ele só
  precisa estar rodando em segundo plano; não é preciso abrir a janela.
- Um periférico **Logitech sem fio com bateria**.

### Opção 1: baixar o .exe (mais fácil)

1. Baixe o `G703Battery.exe` na página de [**Releases**](../../releases/latest).
2. Abra o arquivo. Não precisa instalar nem ser administrador.
3. O widget aparece ao lado do relógio. Clique direito nele → **Iniciar com o Windows**.

> [!NOTE]
> O executável não tem assinatura digital paga, então o Windows SmartScreen pode avisar
> *"O Windows protegeu o computador"*. Clique em **Mais informações → Executar assim mesmo**.
> Se preferir não confiar num `.exe`, use a opção 2: é o mesmo app, a partir do código.

### Opção 2: rodar pelo código-fonte

```powershell
git clone https://github.com/gustavofmiguel/battery-taskbar.git
cd battery-taskbar
python -m pip install -r requirements.txt
pythonw run.py
```

## 🔒 Privacidade e o que o app altera

O app foi feito para ser previsível e fácil de remover:

- 🌐 **Não acessa a internet.** Conversa apenas com o G HUB na sua própria máquina
  (`127.0.0.1:9010`). Nenhum dado é coletado ou enviado.
- 🔑 **Não pede administrador.** Grava só no registro do seu usuário (`HKCU`):

  | Chave | Para quê |
  |---|---|
  | `HKCU\Software\G703Battery` | Suas preferências e o ajuste de posição |
  | `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` → `G703Battery` | Só se você marcar *Iniciar com o Windows* |
  | `HKCU\Software\Classes\AppUserModelId\G703Battery` | Nome que aparece nas notificações |

- 🔔 **Notificações** são mostradas pelo Windows PowerShell, num processo sem janela que roda
  um script fixo e legível ([`notify.py`](src/g703tray/notify.py)).

## 🧹 Desinstalar

1. Clique direito no widget → desmarque **Iniciar com o Windows** → **Sair**.
2. Apague o `G703Battery.exe` (ou a pasta do código).
3. *(Opcional)* Para não deixar nenhum rastro, cole no PowerShell:

```powershell
Remove-Item HKCU:\Software\G703Battery -Recurse -ErrorAction SilentlyContinue
Remove-Item HKCU:\Software\Classes\AppUserModelId\G703Battery -Recurse -ErrorAction SilentlyContinue
Remove-ItemProperty HKCU:\Software\Microsoft\Windows\CurrentVersion\Run -Name G703Battery -ErrorAction SilentlyContinue
```

> [!TIP]
> Apagou a luz do mouse pelo painel? Reacenda **antes** de remover o app; senão ela continua
> apagada (dá para religar depois pelo próprio G HUB).

## ❓ Perguntas frequentes

<details>
<summary><b>O widget mostra "–" mesmo com o mouse ligado</b></summary>

<br>

- Confira se o **G HUB** está rodando (ícone na bandeja do Windows).
- Mexa o mouse: alguns dispositivos dormem e só voltam a responder quando usados.
- Depois de suspender o PC, o número some por alguns segundos até a próxima leitura. Isso é
  esperado: o app prefere não mostrar um valor antigo.
- A API local do G HUB não é oficial. Se ela mudar numa atualização da Logitech, o widget pode
  parar de ler até ser ajustado. Abra uma *issue* nesse caso.

</details>

<details>
<summary><b>Funciona com outros mouses além do G703?</b></summary>

<br>

O app foi feito e testado com o **G703 LIGHTSPEED**, mas lê qualquer dispositivo que o G HUB
lista com bateria: outros mouses, teclados e headsets sem fio da Logitech. Se o seu não
aparecer, abra uma *issue* dizendo o modelo.

</details>

<details>
<summary><b>O widget ficou desalinhado na barra</b></summary>

<br>

Barras personalizadas (Windhawk, temas etc.) podem deslocar o widget. Ajuste a posição em
pixels (valores negativos são permitidos; comece perto de 0) e reinicie o app:

```powershell
$k = "HKCU:\Software\G703Battery"
if (-not (Test-Path $k)) { New-Item $k | Out-Null }
New-ItemProperty $k -Name OffsetX -Value 0 -PropertyType DWord -Force | Out-Null  # + = direita
New-ItemProperty $k -Name OffsetY -Value 0 -PropertyType DWord -Force | Out-Null  # + = para baixo
```

</details>

<details>
<summary><b>Aparece por cima de jogos ou vídeos?</b></summary>

<br>

Não: o widget some sozinho quando um app ocupa a tela inteira (jogos, vídeos do YouTube, F11
no navegador, apresentações) e volta quando você sai da tela cheia. Se algum jogo específico
escapar, abra uma *issue* com o nome dele.

</details>

<details>
<summary><b>Posso usar com a barra de tarefas no topo ou na lateral?</b></summary>

<br>

Ainda não. Por enquanto só a barra embaixo, que é a única posição que o Windows 11 oferece
sem programas extras.

</details>

## 🛠️ Para desenvolvedores

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest     # testes (criam e apagam chaves de teste no seu HKCU)
python run.py        # roda sem empacotar
.\build.ps1          # gera dist\G703Battery.exe
```

<details>
<summary><b>Estrutura do código</b></summary>

<br>

| Arquivo | Responsabilidade |
|---|---|
| [`ghub_client.py`](src/g703tray/ghub_client.py) | Lê os dispositivos e a bateria pelo WebSocket local do G HUB |
| [`view.py`](src/g703tray/view.py) | Transforma as leituras em cores, textos e estados |
| [`widget_render.py`](src/g703tray/widget_render.py) | Desenha o anel e o painel (Pillow, com antisserrilhado) |
| [`win32ui.py`](src/g703tray/win32ui.py) | Janelas transparentes, barra de tarefas e tela cheia (Win32) |
| [`notify.py`](src/g703tray/notify.py) | Regras e envio das notificações |
| [`app.py`](src/g703tray/app.py) | Junta tudo: leitura em segundo plano, eventos e painel |

</details>

---

<div align="center">
<sub>Projeto pessoal, sem relação com a Logitech. Logitech, G HUB e G703 são marcas da Logitech.<br>
As imagens acima foram geradas pelo próprio código de desenho do app.</sub>
</div>
