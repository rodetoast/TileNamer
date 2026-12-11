# TileNamer STL V3 수동 테스트 후속 2A

2026-12-11 · [구현 소스](https://github.com/rodetoast/TileNamer/commit/77ab229f8674cb246e66ebc5a6b1dd64a5cc7786) · Windows 개발 PC의 PySide6 제품 위젯을 합성 v9 프로젝트로 실행하고 Qt offscreen에서 캡처했다.

## 대표 화면

| 화면 | 확인 내용 |
| --- | --- |
| [Solid · Light](01-solid-selection-and-diagnostics.png) | 2×1 브릿지를 클릭했을 때 실제 두 셀을 감싸는 보라색 선택과 하늘색 호버. 누락·불일치·대체·점유가 상세에서 구분된다. |
| [Wall · Dark](02-wall-fallback-warning.png) | 직접 대각선 후보가 없는 위치에 `Wall_Inner`를 경고와 함께 사용한다. 화면의 누락과 대체 경고는 별도로 집계한다. |
| [Top Sequence · Dark](03-irregular-selection-overlays-off.png) | 예시와 진단을 모두 끈 상태에서도 비정형 타일의 실제 세 셀에 선택선이 남고 빈 셀을 감싸지 않는다. |
| [좌표별 툴팁](04-coordinate-tooltip.png) | 필요 역할은 `Platform_Center`이며 실제로는 인접한 `Solid_RightTopBridge`가 해당 위치를 점유한다. |

## 판정 근거

좌표는 미리보기 좌상단 `(0, 0)` 기준이다. [참조 게임 규칙 분석](../../../PLATFORMER_TILE_EDITOR_ROLE_RULE_ANALYSIS.md)의 Bridge·Wall 대체 및 멀티셀 우선순위를 유지했다.

| 합성 사례 | 판정 |
| --- | --- |
| Solid 종합에서 등록이 전혀 없음 | 패턴 88셀 중 빨간 실제 누락 82셀, 선택 브릿지 미등록 6셀. 예시는 실제 배치 수에 포함되지 않는다. |
| Solid `(5, 0)` | `Solid_LeftTopBridge`와 연결된 대체 후보가 없다. 선택 역할 미등록이며 등록 위치로 이동할 수 있다. |
| Solid `(5, 2)` | 요구 역할 `Solid_LeftBridge` 대신 `Solid_Left`를 기존 Bridge 규칙에 따라 허용 대체한다. |
| Wall `(10, 1)` | `Wall_InnerBackslash` 대신 `Wall_Inner`를 경고와 함께 배치한다. 경고는 남고 실제 누락에는 중복 집계하지 않는다. |
| Solid `(2, 0)` | `Solid_RightTopBridge`의 기준은 `(1, 0)`이며 인접 `Platform_Center` 셀까지 점유한다. 독립 `Platform_Center` 후보 없이도 성립한다. |
| Solid `(3, 0)` | 2×1 `Platform_Center` 후보는 등록돼 있지만 해당 슬롯에는 배치할 수 없다. 등록 역할에는 포함하고 불일치로 표시한다. |
| Solid `(17, 1)` | `Solid_Inner` 위치를 나중에 `(18, 1)` 기준의 `Solid_Right` 2×1 후보가 채운다. 기준 소스에서는 이전 누락 셀과 실제 타일이 중첩됐다. 최종 점유만 남기고 실제로 비어 있는 이웃 셀은 계속 누락으로 표시한다. |

Top Sequence의 상세와 요약은 Start·Repeat·End 슬롯 개수가 아니라 그 슬롯을 구성하는 논리 셀 수를 표시한다. 예를 들어 3셀 Start만 등록하면 12셀 중 3셀 배치, 9셀 누락이다. 비정형 후보가 고의로 비워 둔 셀은 비정형 타일의 빈 셀로 구분한다.

## 확인 방법과 범위

- [개발자 명령](../../../README.md#개발자-콘솔과-cli)에서 `load-project`, `preview Solid`, `preview-cell 2 0`을 순서대로 실행한다. 조회 결과에 요구 역할, 직접·대체 후보, 실제 사용 역할과 실제 점유, 대체 이유가 포함된다.
- 기준 소스와 현재 소스에서 14개 패턴과 패턴당 100개의 결정적 합성 후보 조합을 비교했다. 배치 좌표, 선택 후보, 실제 사용 역할, 점유 및 대체 이유가 1,400개 모두 같았고, 중복 진단 32건을 제거했다.
- 배치·가이드·대체·클릭 탐색·프로젝트·CLI 관련 테스트 156개, 마감 후 관련 87개와 탐색 중심 8개를 통과했다. `compileall`과 Git diff 검사도 통과했다. 물리 입력, 네이티브 Windows 창, 별도 PC 및 운영 EXE 검증은 이번 범위 밖이다.
