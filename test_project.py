"""가계부 정제 규칙과 14주차 수정 후의 분석 결과를 검증한다."""
import csv
from pathlib import Path

import pytest

import config
from main import main, 읽기, 정제, 분석하고_출력하기


가계부 = config.DOMAINS["가계부"]


def test_정상_금액은_남는다():
    행 = {"날짜": "2026-03-02", "항목": "통신", "금액": "17013"}
    남김, 버림 = 정제([행], 가계부)

    assert 남김 == [("2026-03-02", "통신", 17013)]
    assert sum(버림.values()) == 0


@pytest.mark.parametrize("금액, 사유", [
    pytest.param("", "수치가 비어 있음", id="empty"),
    pytest.param("   ", "수치가 비어 있음", id="spaces"),
    pytest.param(None, "수치가 비어 있음", id="missing"),
    pytest.param("abc", "숫자가 아님", id="text"),
])
def test_제외_사유를_구분한다(금액, 사유):
    행 = {"날짜": "2026-03-06", "항목": "식비", "금액": 금액}
    남김, 버림 = 정제([행], 가계부)

    assert 남김 == []
    assert 버림[사유] == 1
    assert sum(버림.values()) == 1


def test_쉼표가_있는_금액도_남는다():
    """천 단위 쉼표 때문에 정상 지출이 통계에서 빠지는 오류를 막는다."""
    행 = {"날짜": "2026-03-02", "항목": "식비", "금액": "35,366"}
    남김, 버림 = 정제([행], 가계부)

    assert 남김 == [("2026-03-02", "식비", 35366)]
    assert sum(버림.values()) == 0


@pytest.mark.parametrize("금액, 유효", [
    ("-1", False),
    ("0", True),
    ("100000", True),
    ("100001", False),
])
def test_금액_범위의_양끝을_포함한다(금액, 유효):
    행 = {"날짜": "2026-03-04", "항목": "교통", "금액": 금액}
    남김, 버림 = 정제([행], 가계부)

    if 유효:
        assert 남김 == [("2026-03-04", "교통", int(금액))]
        assert sum(버림.values()) == 0
    else:
        assert 남김 == []
        assert 버림["범위 밖"] == 1


def test_없는_파일은_오류를_낸다(tmp_path):
    with pytest.raises(FileNotFoundError):
        읽기(tmp_path / "없는파일.csv")


def test_가계부_분석_결과가_유지된다(capsys):
    """수업에서 배포한 가계부 원본 104행을 기준으로 확인한다."""
    경로 = Path(__file__).resolve().parent / 가계부["파일"]
    행들 = 읽기(경로)
    남김, 버림 = 정제(행들, 가계부)

    assert len(행들) == 104
    assert len(남김) == 100
    assert 버림 == {"수치가 비어 있음": 4, "숫자가 아님": 0, "범위 밖": 0}
    assert sum(금액 for 날짜, 항목, 금액 in 남김) == 3_086_483

    분석하고_출력하기(남김, 가계부)
    출력 = capsys.readouterr().out
    줄목록 = [줄.split() for 줄 in 출력.splitlines()]
    assert ["교통", "750,180", "원"] in 줄목록
    assert ["식비", "21", "건"] in 줄목록
    assert ["식비", "100,000", "원"] in 줄목록
    assert "전체 평균: 30864.8 원" in 출력


def test_식비만_찾는다(capsys):
    main(["가계부", "--find", " 식비 "])
    출력 = capsys.readouterr().out
    assert "[식비 검색 결과]" in 출력
    assert "합계: 559,905 원" in 출력
    assert "건수: 21 건" in 출력
    assert "최댓값: 100,000 원" in 출력
    assert "평균: 26,662.1 원" in 출력
    assert "교통" not in 출력


def test_없는_분류는_안내하고_파일을_만들지_않는다(tmp_path, capsys):
    경로 = tmp_path / "결과.csv"
    with pytest.raises(SystemExit) as 오류:
        main(["--find", "없는분류", "--export", str(경로)])
    assert 오류.value.code == 2
    assert "일치하는 분류가 없습니다" in capsys.readouterr().err
    assert not 경로.exists()


def test_전체_집계표를_합계순으로_저장한다(tmp_path):
    경로 = tmp_path / "결과.csv"
    main(["--export", str(경로)])
    with 경로.open(encoding="utf-8-sig", newline="") as 파일:
        표 = list(csv.reader(파일))
    assert 표[0] == ["분류", "합계", "건수", "최댓값"]
    assert [행[0] for 행 in 표[1:]] == ["교통", "통신", "생활", "식비", "문화"]
    assert sum(int(행[1]) for 행 in 표[1:]) == 3_086_483
    assert sum(int(행[2]) for 행 in 표[1:]) == 100
    assert 표[1] == ["교통", "750180", "21", "100000"]


def test_검색한_분류만_저장한다(tmp_path):
    경로 = tmp_path / "식비.csv"
    main(["--find", "식비", "--export", str(경로)])
    with 경로.open(encoding="utf-8-sig", newline="") as 파일:
        표 = list(csv.reader(파일))
    assert 표 == [["분류", "합계", "건수", "최댓값"], ["식비", "559905", "21", "100000"]]
