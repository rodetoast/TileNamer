## 최신 개발 세션 시작 안내 (2026-11-17)

소스 저장소는 [rodetoast/TileNamer](https://github.com/rodetoast/TileNamer)로 이전됐습니다. 최신 개발 소스·기획 기록은 **[codex/migration-checkpoint-20261117](https://github.com/rodetoast/TileNamer/tree/codex/migration-checkpoint-20261117)**에서 이어갑니다. [AGENTS.md](AGENTS.md)와 연결된 기존 개발 기록을 먼저 확인하세요.

이 브랜치는 검토된 개발 보존본이며 정식 Release 승인·신규 기능 검증을 의미하지 않습니다. 기존 배포 파일/업데이트 채널과 프로그램 내부 식별자는 그대로 유지합니다. 아래 README와 과거 결정·검증 기록도 보존합니다.

---

# TileNamer

32×32 논리 그리드에서 직사각형 또는 비정형 셀 Shape를 순서대로 선택하고 Platformer Tile Editor
규칙에 맞는 PNG 파일명으로 내보내는 Windows용 PySide6 도구입니다.

## TileNamer v0.1.6 사용법

- 카테고리는 Platform, Solid, Wall, Top Sequence 트리로 구성되며 이름이나 prefix로 검색할 수 있습니다.
- 셀을 클릭하면 1×1 에셋을, 셀 사이를 드래그하면 2×1·1×2·2×2 이상의 멀티셀 에셋을 등록합니다.
- `셀 그리기`는 지나간 셀만 모아 ㄴ자·ㄷ자·계단형 Asset을 만들며, 비선택 cell은 Export에서 투명하게 유지합니다.
- 드래그 중에는 셀/픽셀 크기가 표시되며 `Esc`로 취소할 수 있습니다.
- 완전히 같은 영역을 다시 선택하면 해제되고, 다른 카테고리에서 선택하면 이동합니다. 일부만 겹치면 등록하지 않습니다.
- 우측 목록의 위/아래 버튼으로 출력 순서를 바꾸며 각 에셋은 `TileImages/<prefix>_00.png` 형식으로 저장됩니다.
- 오른쪽 패널의 `출력` 섹션에서 실제 `TileImages` 경로와 PNG 개수를 항상 확인하고 프로젝트별 기본 출력 위치를 변경할 수 있습니다.
- `다른 위치로 내보내기…`는 프로젝트의 기본 출력 위치를 바꾸지 않는 일회성 Export입니다.
- 이미지 파일을 Viewport에 놓아 열거나 교체할 수 있으며, 기존 Assignment 배치를 호환되는 Variant 이미지에 재사용할 수 있습니다.
- `Ctrl+Z`/`Ctrl+Y`로 Assignment와 Aseprite 레이어 표시 변경을 실행 취소하거나 다시 실행합니다.
- `Ctrl+마우스 휠`로 확대/축소하고 `Space+드래그`로 Viewport를 이동합니다.
- Aseprite 입력은 레이어 탭에서 원본 계층과 표시 상태를 확인하고 임시 composite를 다시 렌더할 수 있습니다.
- Aseprite를 열면 Cel 배치와 레이어 픽셀 주기를 분석해 Layer별 32×32 Grid phase를 자동 준비합니다. 신뢰도가 낮은 레이어만 `고급 정렬 설정`의 수동 Grid fallback을 사용합니다.
- 레이어 위치 보정값은 별도 적용 checkbox 없이 즉시 composite에 반영되며 원본 문서는 수정하지 않습니다.
- 등록된 타일 목록은 현재 composite에서 매번 생성한 nearest-neighbor thumbnail을 표시합니다.
- Light/Dark 테마와 투명 영역 checkerboard를 전역 설정으로 기억하며, Source 픽셀과 Export 결과는 변경하지 않습니다.
- 프로젝트별 임시 태그를 추가·이름 변경·삭제하여 별도의 Export prefix로 사용할 수 있습니다.
- 상단 `배치 미리보기`에서 현재 등록 타일을 실제 이웃 규칙에 적용한 결과를 별도 창으로 확인할 수 있습니다. 표시용 예시와 진단은 독립적으로 제어하며, 역할·셀 집계 및 접을 수 있는 역할별 상세를 제공합니다.
- `리소스 교체`는 Assignment와 임시 태그를 유지한 채 호환되는 Source만 안전하게 교체합니다.
- Aseprite 자동 새로고침은 저장 이벤트를 debounce하여 반영하며 설정에서 끌 수 있습니다.
- 신뢰 가능한 문서/Tilemap grid metadata가 있으면 미리보기 확인 후 레이어 정렬값을 자동 적용할 수 있습니다.
- 전체 기능 안내와 단축키는 프로그램의 `도움말` 메뉴에서 바로 확인할 수 있습니다.

Top Sequence도 다른 카테고리와 동일하게 사각형 또는 셀 그리기 Shape를 선택하고, bounding 크기 그대로
`Solid_TopSequence_<Start|Repeat|End>_<00|01>_00.png` 형식으로 내보냅니다.

## 실행

```powershell
python -m pip install -r requirements.txt
python main.py
```

또는 `run_app.bat`을 실행합니다. Aseprite 입력은 `ASEPRITE_PATH` 환경 변수 또는
일반 설치 경로에서 `Aseprite.exe`를 자동 탐색합니다.

GUI를 열지 않고 설치 상태만 확인하려면 `run_app.bat --check`를 실행합니다.

`run_app.bat --version`은 소스 버전, `run_app.bat --diagnostics`는 리소스 검사와 Aseprite 탐색 결과를 JSON으로 표시합니다. 호스트는 실행하지 않으며 필수 리소스 검사 실패는 종료 코드 1입니다. `도움말 > 진단 / 작업 기록`에서 결과를 복사하거나 로컬 기록 폴더를 열 수 있습니다. 일반 Windows GUI 시작 시 사용자 데이터의 `SOUTHPAW GAMES/TileNamer/diagnostics` 아래에 용량 제한이 있는 작업 기록이 저장됩니다.

### 개발자 콘솔과 CLI

`도움말 > 개발자 콘솔`이나 `run_app.bat --debug-console`로 콘솔을 엽니다. 콘솔의 체크박스, `log on` 또는 시작 시 `--debug`로 해당 세션의 상세 로그를 켤 수 있습니다. 실패 단계, 종료 코드, PNG·JSON 생성 여부, 출력 유무 및 소요 시간을 기록합니다. 회전 로그와 명령 결과에서는 원본 경로·레이어 이름·CLI 원문을 제외합니다. 오류 팝업의 상세 보기와 복사에는 로컬 CLI 응답이 포함될 수 있으므로 공유 전에 내용을 확인하세요.

| 명령 | 동작 |
| --- | --- |
| `help`, `status` | 명령 목록과 현재 이미지 크기, 격자, 등록 수, 테마 및 변경 상태 조회 |
| `load <파일 경로>` | 실제 이미지/Aseprite 로드. GUI 콘솔에서는 저장하지 않은 작업이 있으면 중단 |
| `load-project <프로젝트 경로>` | 기존 프로젝트 로더로 저장된 타일 등록을 읽기. 저장하지 않은 작업이 있으면 중단 |
| `layers`, `layer <번호> <on\|off>` | 현재 레이어 번호와 표시 상태 조회 및 실제 재렌더 |
| `grid image`, `grid document`, `grid layer <번호>` | 사용 가능한 격자 기준 선택. GUI에서는 기존 변경 확인 절차 적용 |
| `preview <세트> [패턴]` | 현재 이미지의 실제 배치 계산 및 역할·셀 수 조회. 예를 들어 `preview Solid 외곽` |
| `preview-cell <x> <y>` | 열린 미리보기에서 좌상단 `0 0` 기준의 논리 셀 판정 조회. 요구 역할, 직접·대체 후보, 실제 사용 역할·기준 좌표·점유 셀과 대체 이유 포함 |
| `capture <새 PNG 경로>`, `capture-preview <새 PNG 경로>` | 주 창 또는 미리보기의 Qt 콘텐츠 캡처. 기존 파일 덮어쓰기를 거부하며 Windows 제목 표시줄은 캡처 범위 밖 |
| `log on`, `log off` | 현재 프로세스의 상세 기록 전환 |

자동 검증은 Python에서 `main.py --debug-command`를 반복해 한 세션에서 순서대로 실행합니다. 기본은 화면이 없는 Qt 세션과 임시 설정입니다. 명령별 JSON 한 줄을 출력하고 첫 실패에서 중단합니다. 모두 성공하면 종료 코드 0, 실패하면 1을 반환합니다. 해당 실행의 작업 기록을 로컬 회전 로그에도 남기려면 시작할 때 `--debug`를 지정합니다. 캡처에 포함되는 작업 이미지와 레이어 이름은 공개 전에 검토하세요.

```powershell
python main.py --debug-command 'load C:\QA\synthetic sheet.aseprite' --debug-command layers --debug-command 'layer 2 off' --debug-command 'grid document' --debug-command 'preview Solid' --debug-command 'capture-preview C:\QA\preview.png'
```

```powershell
python main.py --debug-command 'load-project C:\QA\synthetic.tilenamer.json' --debug-command 'preview Solid' --debug-command 'preview-cell 2 0'
```

`preview`의 `registered_roles`는 직접 후보가 있는 역할 수이며 크기가 맞지 않는 후보도 포함합니다. `placed_cells`는 멀티셀 점유와 대체를 포함해 실제로 채워진 논리 셀 수입니다. 기존 `ready_roles`와 `cells`는 호환용으로 유지하며, 좌표별 판정은 `preview-cell`에서 확인합니다.

향후 Windows EXE를 만들 때는 루트의 다중 해상도 `icon.ico`를 정식 아이콘으로 사용해
`PyInstaller --icon=icon.ico ...` 또는 spec 파일의 `icon='icon.ico'`를 지정해야 합니다.
이번 소스 체크포인트에는 EXE 빌드 결과물을 포함하지 않습니다.

## 분석 자료 재생성

```powershell
python scripts/analyze_references.py
```

이 명령은 참고 폴더를 수정하지 않고 루트의 `analysis_reference_names.json`,
`analysis_tile_samples.json`, `tile_names.json`만 갱신합니다.

## 테스트

```powershell
python -m pytest
python -m compileall -q main.py src tests scripts
```
