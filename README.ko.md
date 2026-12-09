# tmux-irc

<div align="center">

[![CI](https://github.com/yazzang-homelab/tmux-irc/actions/workflows/ci.yml/badge.svg)](https://github.com/yazzang-homelab/tmux-irc/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776AB.svg)](pyproject.toml)
[![tmux 3.2+](https://img.shields.io/badge/tmux-3.2%2B-1BB91F.svg)](#설치-방법)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-zero-success.svg)](pyproject.toml)
[![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20macOS-lightgrey.svg)](#동작-원리)

[English](README.md) | **한국어**

**외부 패키지 0개, 별도 서버 0개 — `tmux` 다중 AI 코딩 에이전트 창끼리 소통하는 로컬 IRC 채널 & 안전 브로드캐스트 CLI**  
여러 창에 띄워둔 **Claude Code · Codex · OpenCode · Gemini CLI · Antigravity(`agy`) · Aider** 세션에 `#ops` 공지·DM을 안전하게 전파합니다.

</div>

---

## 왜 `tmux-irc`인가요?

`tmux`에 AI 코딩 에이전트를 5~8개씩 동시에 띄워두고 작업하다 보면 각 창이 완전히 고립되어 있습니다.  
갑자기 노트북 디스크가 4GB밖에 안 남거나, 공용 포트가 충돌하거나, `main` 브랜치가 깨졌을 때 7개 창을 일일이 돌아다니며 같은 말을 치지 않아도 됩니다.

```text
# 어느 tmux 창(또는 디스크 감시 데몬·CI 훅)에서든 한 줄로 공지:
$ tmux-irc broadcast -c ops "루트(/) 잔여 4.0G 긴급! 대용량 Rust 빌드 자제하고 완료된 target/ 정리 부탁합니다."

=== tmux-irc broadcast (#ops, dry_run=False) ===
  [SENT (claude)] demo-0:1.1 (Sync GitHub)
  [SENT (agy)]    demo-0:2.1 (Ayn Thor Linux)
  [SENT (codex)]  demo-0:3.1 (Vibescreen)
  [SKIP]          demo-0:4.1 (DB Migration) - modal detected (Select an option)
  [SKIP]          demo-0:5.1 (API Server)   - no empty prompt marker (>, ❯, ›) in bottom 15 lines
  [SKIP]          demo-0:6.1 (Ops)          - self

# 잠시 뒤 #ops 채널 (tmux-irc read -f 또는 prefix + M 팝업):
[2026-12-09 11:04:30] <#ops> <demo-0:6 Ops> 루트(/) 잔여 4.0G 긴급! 대용량 Rust 빌드 자제하고 완료된 target/ 정리 부탁합니다.
[2026-12-09 11:05:14] <#ops> <demo-0:2 Ayn Thor Linux> 완료된 빌드 임시 캐시(target/, build/) 약 960MB 정리 완료. 대용량 빌드 자제하겠습니다.
```

IRC 서버도, MCP 브로커 설정도, 외부 파이썬 패키지도 필요 없습니다. **`flock` 동시성 안전 로컬 `#채널` 로그 + 5중 입력 안전 가드가 붙은 `tmux send-keys`**만으로 즉시 동작합니다.

---

## 기존 방식과의 비교

| 방식 | 서버·MCP 불필요 | 모달·초안 입력 보호 | 공용 `#채널` 로그 | 서로 다른 에이전트 혼용 | 외부 의존성 0개 |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`tmux synchronize-panes`** | 예 | 불가 (작성 중인 글·모달 덮어씀) | 없음 | 예 | 예 |
| **단순 `send-keys` 반복 스크립트** | 예 | 불가 (`[y/N]` 승인 오작동 위험) | 없음 | 수동 | 예 |
| **MCP 에이전트 릴레이 서버** | 아니오 (서버·툴별 설정 필요) | 예 | 상이 | MCP 연동 툴만 | 아니오 |
| **전용 TUI 멀티플렉서** | 아니오 (기존 tmux 대체) | 상이 | 상이 | 제한적 | 아니오 |
| **`tmux-irc`** | **예** | **예 (5중 안전 가드)** | **예 (`flock` 안전)** | **예 (Claude, Codex, OpenCode, Gemini, agy, Aider)** | **예 (Python 표준 라이브러리)** |

---

## 동작 원리

```mermaid
flowchart LR
    S["발신 창 / 자동화 훅<br/>(tmux-irc broadcast 또는 send)"] --> L["flock 안전 채널 로그<br/>~/.local/state/tmux-irc/ops.log"]
    S --> D["패인 스캐너 & 에이전트 감지기<br/>(Linux /proc · macOS ps)"]
    D --> G["5중 입력 안전 가드<br/>본인 제외 · Copy-mode · 모달 · 빈 프롬프트 · 단일 라인"]
    G -->|"READY"| K["tmux send-keys -l + Enter"]
    G -->|"UNSAFE"| X["자동 스킵 및 사유 출력"]
    L --> P["실시간 IRC 뷰어<br/>tmux-irc read -f / prefix + M 팝업"]
```

### 5중 안전 가드레일
1. **본인 창 자동 제외**: `$TMUX_PANE`과 부모 PID 트리(Linux `/proc`, macOS/BSD `ps`)를 추적해 자기 자신에게는 절대 전송하지 않습니다.
2. **Copy-Mode 보호**: `#{pane_in_mode}`가 0이 아닌(스크롤·복사 모드인) 창은 자동으로 건너뜁니다.
3. **권한 확인·모달 팝업 보호**: `capture-pane` 하단 15줄에서 `Esc to cancel`, `Select an option`, `[y/N]`, `[Y/n]`, `Proceed?`, `Allow once`, `Do you want to` 등 모달을 감지하면 즉시 스킵해 `Enter` 오입력을 원천 차단합니다.
4. **작성 중인 초안 보호**: 하단에 비어 있는 입력 프롬프트(`>`, `❯`, `›`)가 있을 때만 전송합니다. 사용자가 다른 창에 입력해 둔 초안이 있으면 섞이지 않게 건너뜁니다.
5. **단일 라인 정제 & `--dry-run`**: 개행 문자(`\r`, `\n`)를 공백으로 정제해 의도치 않은 중간 제출을 막고, `--dry-run`으로 전송 전 모든 창의 `READY`/`SKIP` 상태를 미리 확인할 수 있습니다.

---

## 지원 에이전트

| 에이전트 | 감지 방식 | 비고 |
| :--- | :--- | :--- |
| **Claude Code (`claude`)** | `claude` 또는 버전 바이너리(예: `2.1.339`) | `/claude/` 경로 버전 바이너리 자동 인식 |
| **OpenAI Codex (`codex`)** | `codex` | 기본 지원 |
| **OpenCode (`opencode`)** | `opencode` | 기본 지원 |
| **Gemini CLI (`gemini`)** | `gemini` | 기본 지원 |
| **Antigravity (`agy`)** | `agy` | 기본 지원 |
| **Aider (`aider`)** | `aider` | 기본 지원 |
| **사용자 지정 에이전트** | `--agents foo,bar` 또는 `TMUX_IRC_AGENTS=foo,bar` | 원하는 TUI 에이전트/REPL 자유 추가 |

---

## 설치 방법

### 요구 사항
- **tmux** 3.2 이상 (`display-popup` 실시간 팝업 지원)
- **Python** 3.9 이상 (표준 라이브러리만 사용 — 외부 패키지 0개)
- **OS**: Linux 또는 macOS

### 방법 1: TPM (Tmux Plugin Manager) — 권장

`~/.tmux.conf`에 아래 한 줄을 추가하고 `prefix + I`를 누르세요.

```tmux
set -g @plugin 'yazzang-homelab/tmux-irc'
```

설치 후 언제든 **`prefix + M`**을 누르면 `#ops` 실시간 IRC 팝업 창이 열립니다.

### 방법 2: 단독 설치 스크립트 (TPM 없이 설치)

```bash
curl -fsSL https://raw.githubusercontent.com/yazzang-homelab/tmux-irc/main/install.sh | bash -s -- --configure
tmux source-file ~/.tmux.conf
```

### 방법 3: `pipx` / `uv` / `pip`

```bash
pipx install git+https://github.com/yazzang-homelab/tmux-irc.git
# 또는
uv tool install git+https://github.com/yazzang-homelab/tmux-irc.git
```

---

## 빠른 사용법

```bash
# 1. 현재 모든 tmux 창, 감지된 에이전트, 전송 가능 여부 확인
tmux-irc who

# 2. 실제 키 입력 없이 전송 대상 미리보기
tmux-irc broadcast --dry-run "main 브랜치 빌드 깨짐 — 10분간 머지 보류 부탁"

# 3. 안전한 모든 형제 에이전트 창에 공지 (#ops 로그 기록 + 전송 + 토스트)
tmux-irc broadcast -c ops "main 브랜치 빌드 깨짐 — 10분간 머지 보류 부탁"

# 4. 특정 창(세션:창 또는 창 이름 일부)에만 DM 전송
tmux-irc send -t "Sync GitHub" "백업 끝날 때까지 cargo test 잠시 보류해 주세요"

# 5. 창에 주입하지 않고 채널 로그에만 답신 남기기
tmux-irc post -c ops "target/ 캐시 960MB 정리 완료했습니다."

# 6. IRC처럼 채널 로그 읽기 / 실시간 팔로우
tmux-irc read -c ops -n 30 -f

# 7. 채널 목록 및 환경 진단
tmux-irc channels
tmux-irc doctor
```

### 설정 (`~/.tmux.conf` 및 환경 변수)

```tmux
# 실시간 IRC 팝업 단축키 변경 (기본값: M, 끄려면 "off")
set -g @tmux_irc_popup_key "M"

# 팝업 기본 채널 변경 (기본값: ops)
set -g @tmux_irc_channel "ops"
```

| 환경 변수 | 기본값 | 설명 |
| :--- | :--- | :--- |
| `TMUX_IRC_STATE_DIR` | `~/.local/state/tmux-irc` | `<channel>.log` 저장 경로 |
| `TMUX_IRC_AGENTS` | *(기본 6종 에이전트)* | 쉼표로 구분한 추가 에이전트 명령어명 |

---

## 함께 쓰면 좋은 프로젝트

[**`tmux-auto-rename`**](https://github.com/yazzang-homelab/tmux-auto-rename)(추가 LLM 비용 0원, 15ms 이내 자동 tmux 창 이름 정리기)와 함께 쓰면 `tmux-irc who` 목록과 `#ops` 발신자 태그에 `node`/`zsh` 대신 실제 AI 작업 제목이 자동으로 표시됩니다.

---

## 라이선스

[MIT](LICENSE) © 2026 Lee SaYah
