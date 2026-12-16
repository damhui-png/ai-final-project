# -*- coding: utf-8 -*-
"""CSV를 분류별로 집계하고 원하는 분류를 찾거나 표를 저장한다.

    python3 main.py
    python3 main.py 가계부 --find 식비
    python3 main.py 가계부 --export 결과.csv
"""
import argparse
import csv
from pathlib import Path
from unicodedata import normalize

import config


def 읽기(경로):
    """CSV 파일을 읽어 사전 목록으로 돌려준다."""
    행들 = []
    with open(경로, encoding="utf-8") as f:
        for 행 in csv.DictReader(f):
            행들.append(행)
    return 행들


def 정제(행들, 설정):
    """쓸 수 없는 행을 걸러 내고 (날짜, 분류, 수치) 목록으로 바꾼다."""
    남김 = []
    버림 = {"수치가 비어 있음": 0, "숫자가 아님": 0, "범위 밖": 0}

    for 행 in 행들:
        분류 = 행[설정["분류열"]]
        원값 = 행[설정["수치열"]]

        if 원값 is None or 원값.strip() == "":
            버림["수치가 비어 있음"] += 1
            continue

        try:
            값 = int(원값.replace(",", ""))
        except ValueError:
            버림["숫자가 아님"] += 1
            continue

        if 값 < 0 or 값 > 설정["최댓값"]:
            버림["범위 밖"] += 1
            continue

        남김.append((행[설정["날짜열"]], 분류, 값))

    return 남김, 버림


def 묶기(남김):
    """분류별 [합계, 건수, 최댓값]을 한 번에 계산한다."""
    결과 = {}
    for 날짜, 분류, 값 in 남김:
        if 분류 not in 결과:
            결과[분류] = [0, 0, 값]
        결과[분류][0] += 값
        결과[분류][1] += 1
        if 값 > 결과[분류][2]:
            결과[분류][2] = 값
    return 결과


def 표_찍기(제목, 표, 단위=""):
    """큰 값부터 출력하고 동점일 때는 처음 등장한 순서를 유지한다."""
    print()
    print("[%s]" % 제목)
    for 분류 in sorted(표, key=lambda k: -표[k]):
        print("  %-12s %10s %s" % (분류, format(표[분류], ","), 단위))


def 분석하고_출력하기(남김, 설정):
    """분류별 합계 · 건수 · 최댓값과 전체 평균을 화면에 찍는다."""
    단위 = 설정["단위"]
    묶음 = 묶기(남김)
    표_찍기("분류별 합계", {k: v[0] for k, v in 묶음.items()}, 단위)
    표_찍기("분류별 건수", {k: v[1] for k, v in 묶음.items()}, "건")
    표_찍기("분류별 최댓값", {k: v[2] for k, v in 묶음.items()}, 단위)

    print()
    if len(남김) > 0:
        전체합 = 0
        for 날짜, 분류, 값 in 남김:
            전체합 = 전체합 + 값
        print("전체 평균: %.1f %s" % (전체합 / len(남김), 단위))
    else:
        print("전체 평균: 분석할 행이 없습니다")


def 분류_찾기(묶음, 검색어):
    """정확히 일치하는 분류만 남긴다. 앞뒤 공백과 한글 조합 방식은 통일한다."""
    이름 = normalize("NFC", 검색어.strip())
    if 이름 not in 묶음:
        return {}
    return {이름: 묶음[이름]}


def 내보내기(묶음, 경로):
    """합계가 큰 분류부터 새 CSV에 저장한다. 기존 파일은 덮어쓰지 않는다."""
    with open(경로, "x", encoding="utf-8-sig", newline="") as 파일:
        쓰기 = csv.writer(파일)
        쓰기.writerow(["분류", "합계", "건수", "최댓값"])
        for 분류 in sorted(묶음, key=lambda k: -묶음[k][0]):
            합계, 건수, 최댓값 = 묶음[분류]
            쓰기.writerow([분류, 합계, 건수, 최댓값])


def main(argv=None):
    명령 = argparse.ArgumentParser(description="분류별 합계, 건수, 최댓값을 조회합니다.")
    명령.add_argument("도메인", nargs="?", default=config.사용할_도메인,
                      help="분석할 데이터 이름 (기본값: %(default)s)")
    명령.add_argument("--find", metavar="분류", help="해당 분류만 조회합니다.")
    명령.add_argument("--export", metavar="파일.csv", help="집계 결과를 새 CSV에 저장합니다.")
    옵션 = 명령.parse_args(argv)
    이름 = normalize("NFC", 옵션.도메인.strip())
    if 이름 not in config.DOMAINS:
        명령.error("지원하지 않는 데이터입니다. 예: 가계부")
    설정 = config.DOMAINS[이름]
    경로 = Path(__file__).resolve().parent / 설정["파일"]
    try:
        행들 = 읽기(경로)
    except OSError as 오류:
        명령.error(f"데이터를 읽을 수 없습니다. {오류}")
    남김, 버림 = 정제(행들, 설정)

    # 옵션을 생략하면 리팩터링 직후와 같은 분석 결과를 출력한다.
    if 옵션.find is None and 옵션.export is None:
        print("=== %s 분석 ===" % 설정["이름"])
        print("읽은 행 수: %d" % len(행들))
        print("분석할 행 수: %d" % len(남김))
        print("버린 행 수: %d  (%s)" % (
            sum(버림.values()),
            " · ".join("%s %d" % (k, v) for k, v in 버림.items())))
        분석하고_출력하기(남김, 설정)
        return

    묶음 = 묶기(남김)
    if 옵션.find is not None:
        선택 = 분류_찾기(묶음, 옵션.find)
        if not 선택:
            명령.error("일치하는 분류가 없습니다. 가능한 분류: " + ", ".join(sorted(묶음)))
        묶음 = 선택
        단위 = 설정["단위"]
        for 분류, (합계, 건수, 최댓값) in 묶음.items():
            print(f"[{분류} 검색 결과]")
            print(f"합계: {합계:,} {단위}")
            print(f"건수: {건수} 건")
            print(f"최댓값: {최댓값:,} {단위}")
            print(f"평균: {합계 / 건수:,.1f} {단위}")

    if 옵션.export is not None:
        대상 = Path(옵션.export)
        if 대상.suffix.lower() != ".csv":
            명령.error("저장할 파일 이름은 .csv로 끝나야 합니다.")
        try:
            내보내기(묶음, 대상)
        except FileExistsError:
            명령.error("이미 있는 파일입니다. 다른 파일 이름을 지정하세요.")
        except OSError as 오류:
            명령.error(f"결과를 저장할 수 없습니다. {오류}")
        print(f"CSV 저장 완료: {대상} (분류 {len(묶음)}개)")


if __name__ == "__main__":
    main()
