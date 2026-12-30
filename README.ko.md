# subtitle-notes

[English](README.md) · **한국어**

유튜브 영상의 공개 자막을 읽기 좋은 마크다운 노트로 바꿔 주는 도구예요. 영상을 보지 않고 글로 공부하고 싶을 때 쓰면 돼요.

영상 링크 목록을 넣으면, 각 영상에 유튜브가 이미 공개해 둔 자막을 받아서 자동 자막의 잡음을 지우고, 문단으로 묶고, 영상마다 노트 한 개와 목차를 만들어요. 폴더 하나를 파일 하나로 합쳐 휴대폰에서 읽거나 AI에게 요약을 맡길 수도 있어요.

```text
links.txt  ──►  subnotes fetch  ──►  notes/001_영상-제목_VIDEOID.md
                                     notes/002_...md
                                     notes/INDEX.md
           ──►  subnotes merge  ──►  notes_all.md
```

## 기능

- 일반 링크, `youtu.be` 링크, 쇼츠, 라이브 링크, 영상 ID, `.txt` 목록, `.csv` 목록을 모두 받아요.
- 원하는 언어 순서대로 자막을 고르고(기본 `ko,en`), 없으면 유튜브 자동 번역(`--translate ko`)이나 아무 언어(`--any-language`)로 대신 받을 수 있어요.
- `[Music]`, `[박수]`, `>>` 같은 표시와 자동 자막에서 겹쳐 나오는 줄을 지워요.
- 문장을 읽기 좋은 문단으로 묶어요. 한국어·일본어·중국어 띄어쓰기도 맞춰요.
- 마크다운(머리말 포함), 텍스트, JSON으로 저장할 수 있고, 문단마다 누르면 그 장면으로 가는 시간 링크를 붙일 수 있어요.
- 목록 파일이 여러 개면 목록마다 폴더를 따로 만들어요.
- 중간에 멈춰도 다시 실행하면 이미 받은 영상은 건너뛰어요.
- 기본값이 조심스러워요. 동시 작업 2개, 요청 사이 대기, 일시적인 오류는 간격을 늘려 다시 시도해요.
- `INDEX.md`, `manifest.json`, `errors.tsv`에 무엇이 왜 실패했는지 남겨요.

## 설치

파이썬 3.10 이상이 필요해요.

```bash
git clone https://github.com/makeouthill6666/subtitle-notes.git
cd subtitle-notes
pip install .
```

설치하면 `subnotes` 명령을 쓸 수 있어요. 설치하지 않고 `src` 폴더에서 `python -m subtitle_notes ...`로 실행해도 돼요.

## 사용법

### 영상 몇 개 받기

```bash
subnotes fetch https://youtu.be/jNQXAC9IVRw -o notes
```

### 목록으로 받기

```text
# links.txt — 한 줄에 링크 하나, " #" 뒤의 글은 메모로 남아요
https://www.youtube.com/watch?v=jNQXAC9IVRw   # Me at the zoo
```

```bash
subnotes fetch -i links.txt -o notes --lang ko,en --timestamps
```

`url` 열(과 선택으로 `title` 열)이 있는 CSV도 돼요: `-i links.csv`.

### 목록 여러 개를 한 번에

주제마다 목록 파일을 한 폴더에 넣어요(`examples/lists/` 참고).

```bash
subnotes batch my-lists -o notes --workers 2 --sleep 3
```

`my-lists/01_topic-a.txt`는 `notes/01_topic-a/` 폴더가 돼요.

Windows PowerShell에서는 이렇게 쓰면 돼요.

```powershell
subnotes batch .\my-lists -o "$HOME\Downloads\subtitle-notes" --workers 2 --sleep 3
```

### 폴더를 파일 하나로 합치기

```bash
subnotes merge notes/01_topic-a --title "주제 A"
subnotes merge notes/01_topic-a --split 150000   # 약 15만 자씩 나눠서
```

### 옵션

| 옵션 | 뜻 | 기본값 |
| --- | --- | --- |
| `-o, --out` | 저장할 폴더 | `notes` |
| `-l, --lang` | 원하는 자막 언어 순서 | `ko,en` |
| `--translate LANG` | 원하는 언어가 없으면 유튜브 자동 번역으로 받기 | 꺼짐 |
| `--any-language` | 원하는 언어가 없으면 아무 자막이나 받기 | 꺼짐 |
| `-f, --format` | `md`, `txt`, `json` | `md` |
| `-t, --timestamps` | 문단 앞에 시간 링크 붙이기 | 꺼짐 |
| `--max-chars` | 문단 길이 기준(글자 수) | `700` |
| `-w, --workers` | 동시에 받는 개수 | `2` |
| `-s, --sleep` | 요청 사이 대기 시간(초) | `2` |
| `--retries` | 일시적인 오류 재시도 횟수 | `2` |
| `--force` | 이미 있는 노트도 다시 받기 | 꺼짐 |
| `--no-titles` | 제목을 조회하지 않기(메모나 영상 ID를 씀) | 꺼짐 |

## 실패했을 때

`errors.tsv`와 `INDEX.md` 끝에 실패한 영상과 이유가 나와요.

| 이유 | 뜻 |
| --- | --- |
| `transcripts_disabled` | 올린 사람이 자막을 꺼 뒀어요. |
| `no_transcript` | 원하는 언어 자막이 없어요. `--any-language`나 `--translate ko`를 써 보세요. |
| `video_unavailable`, `age_restricted` | 로그인해야 볼 수 있는 영상이에요. 이 도구는 로그인하지 않아요. |
| `request_blocked`, `ip_blocked` | 유튜브가 지금 네트워크의 요청을 제한하고 있어요. 조금 기다렸다가 `--sleep`을 늘리고 `--workers 1`로 다시 실행해 보세요. 클라우드 서버는 자주 막혀요. |

같은 명령을 다시 실행하면 빠진 영상만 받아요.

## 범위와 주의할 점

- **공개 자막만 다뤄요.** 공개 영상에서 누구나 볼 수 있는 자막만 읽어요. 로그인하지 않고, 유료 강의나 로그인이 필요한 강의 사이트는 지원하지 않아요. 그런 기능을 넣는 PR은 받지 않아요.
- **저작권을 지켜 주세요.** 자막은 영상을 만든 사람의 것이에요. 노트는 개인 공부와 연구에 쓰고, 허락 없이 자막 전문을 다시 올리지 마세요.
- **유튜브 이용약관.** 이 프로젝트는 [youtube-transcript-api](https://github.com/jdepoix/youtube-transcript-api)(MIT 라이선스)를 써요. 이 라이브러리는 유튜브 웹 플레이어가 쓰는 자막 데이터를 읽는데, 공식 API가 아니라서 바뀌거나 막힐 수 있고, 자동화된 접근은 [유튜브 이용약관](https://www.youtube.com/t/terms)에 따라 제한될 수 있어요. 사용에 대한 책임은 쓰는 사람에게 있어요. 기본 대기 시간을 유지하고, 대량으로 돌리지 마세요.
- 제목은 유튜브의 공개 oEmbed 주소에서 가져와요. 이 요청을 빼려면 `--no-titles`를 쓰세요.

이 프로젝트는 YouTube나 Google과 관련이 없고, 그들의 보증을 받은 것도 아니에요.

## 개발

```bash
pip install -e ".[dev]"
python -m pytest -q
```

테스트는 가짜 수집기를 써서 인터넷 없이 돌아가요. 자세한 건 [CONTRIBUTING.md](CONTRIBUTING.md)를 보세요.

## 라이선스

[MIT](LICENSE)
