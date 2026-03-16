#!/usr/bin/env python3
"""
build_json.py - data.json 검증 및 리포트 생성 도구

사용법:
    python scripts/build_json.py                          # data/data.json 검증
    python scripts/build_json.py --validate data/data.json
    python scripts/build_json.py --sort data/data.json    # 정렬 후 재저장
"""

import sys
import io

# Windows 콘솔 UTF-8 출력 처리
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

import json
import os
import argparse
from collections import defaultdict

REQUIRED_FIELDS = ["summary", "description", "issuetype", "priority", "customfield_10016"]
FIBONACCI = {1, 2, 3, 5, 8, 13}
PRIORITIES = {"Highest", "High", "Medium", "Low", "Lowest"}
ISSUE_TYPES = {"Epic", "Story", "Task"}


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def validate_issue(issue, idx):
    """단일 이슈의 유효성 검사. 오류 메시지 리스트 반환."""
    errors = []
    fields = issue.get("fields", {})
    meta = issue.get("_meta", {})
    summary_preview = fields.get("summary", "")[:30]

    # 필수 필드 확인
    for field in REQUIRED_FIELDS:
        if field not in fields:
            errors.append(f"이슈 #{idx+1} ({summary_preview}): 필수 필드 누락 - {field}")

    # issuetype 확인
    issue_type = fields.get("issuetype", {}).get("name", "")
    if issue_type not in ISSUE_TYPES:
        errors.append(f"이슈 #{idx+1}: 허용되지 않는 issuetype='{issue_type}' (허용: {ISSUE_TYPES})")

    # priority 확인
    priority = fields.get("priority", {}).get("name", "")
    if priority not in PRIORITIES:
        errors.append(f"이슈 #{idx+1}: 허용되지 않는 priority='{priority}'")

    # Story Points 피보나치 확인
    sp = fields.get("customfield_10016")
    if sp is not None:
        sp_int = int(sp) if isinstance(sp, float) and sp == int(sp) else sp
        if sp_int not in FIBONACCI:
            errors.append(
                f"이슈 #{idx+1}: SP={sp}이 피보나치(1,2,3,5,8,13)가 아님"
            )

    # Epic 전용: Epic Name 필수
    if issue_type == "Epic" and "customfield_10011" not in fields:
        errors.append(f"이슈 #{idx+1}: Epic에 customfield_10011(Epic Name) 누락")

    # _meta 필드 확인
    if not meta:
        errors.append(
            f"이슈 #{idx+1} ({summary_preview}): _meta 필드 누락 "
            "(advanced-creator.py 자동 링크 불가)"
        )
    else:
        if "role" not in meta:
            errors.append(f"이슈 #{idx+1}: _meta.role 누락")
        if "id" not in meta:
            errors.append(f"이슈 #{idx+1}: _meta.id 누락")
        if meta.get("role") in ("story", "task") and "parent_id" not in meta:
            errors.append(
                f"이슈 #{idx+1} ({summary_preview}): "
                "Story/Task에 _meta.parent_id 누락"
            )

    return errors


def analyze_issues(issues):
    """이슈 배열에서 통계 계산. (stats dict, dangling parent_id set) 반환."""
    stats = defaultdict(list)
    meta_ids = set()
    parent_ids = set()

    for issue in issues:
        fields = issue.get("fields", {})
        meta = issue.get("_meta", {})
        itype = fields.get("issuetype", {}).get("name", "Unknown")
        sp = fields.get("customfield_10016") or 0

        stats[itype].append({
            "summary": fields.get("summary", ""),
            "priority": fields.get("priority", {}).get("name", ""),
            "sp": int(sp) if isinstance(sp, float) else sp,
        })

        if meta.get("id"):
            meta_ids.add(meta["id"])
        if meta.get("parent_id"):
            parent_ids.add(meta["parent_id"])

    dangling = parent_ids - meta_ids
    return dict(stats), dangling


def sort_issues(issues):
    """Epic → Story → Task 순서로 정렬."""
    order = {"Epic": 0, "Story": 1, "Task": 2}
    return sorted(
        issues,
        key=lambda x: order.get(
            x.get("fields", {}).get("issuetype", {}).get("name", ""), 99
        )
    )


def print_report(stats, dangling, errors):
    print("\n" + "=" * 55)
    print("  Jira data.json 검증 리포트")
    print("=" * 55)

    epics = stats.get("Epic", [])
    stories = stats.get("Story", [])
    tasks = stats.get("Task", [])

    ep_sp = sum(e["sp"] for e in epics)
    st_sp = sum(s["sp"] for s in stories)
    tk_sp = sum(t["sp"] for t in tasks)

    print(f"\n[이슈 현황]")
    print(f"  Epic  : {len(epics):3d}개  (총 SP: {ep_sp})")
    print(f"  Story : {len(stories):3d}개  (총 SP: {st_sp})")
    print(f"  Task  : {len(tasks):3d}개  (총 SP: {tk_sp})")
    print(f"  전체  : {len(epics)+len(stories)+len(tasks):3d}개")

    print(f"\n[우선순위 분포]")
    priority_counts = defaultdict(int)
    for issue_list in [epics, stories, tasks]:
        for issue in issue_list:
            priority_counts[issue["priority"]] += 1
    for p in ["Highest", "High", "Medium", "Low", "Lowest"]:
        count = priority_counts.get(p, 0)
        if count > 0:
            print(f"  {p:<10}: {count}개")

    if dangling:
        print(f"\n[경고] 끊어진 parent_id 참조 (advanced-creator.py 링크 실패 가능):")
        for d in dangling:
            print(f"  - {d}")

    if errors:
        print(f"\n[오류] {len(errors)}개 발견")
        for e in errors:
            print(f"  - {e}")
        print("\n결과: 검증 실패")
    else:
        print("\n결과: 검증 통과")

    print("=" * 55 + "\n")


def main():
    parser = argparse.ArgumentParser(description="data.json 검증 및 정렬 도구")
    parser.add_argument("filepath", nargs="?", default="data/data.json",
                        help="검증할 JSON 파일 경로 (기본: data/data.json)")
    parser.add_argument("--validate", action="store_true",
                        help="검증만 실행 (파일 저장 없음)")
    parser.add_argument("--sort", action="store_true",
                        help="Epic→Story→Task 순서로 정렬 후 저장")
    args = parser.parse_args()

    if not os.path.exists(args.filepath):
        print(f"오류: 파일을 찾을 수 없습니다 - {args.filepath}")
        sys.exit(1)

    issues = load_json(args.filepath)
    if not isinstance(issues, list):
        print("오류: data.json은 배열(list) 형식이어야 합니다.")
        sys.exit(1)

    # 각 이슈 검증
    all_errors = []
    for idx, issue in enumerate(issues):
        all_errors.extend(validate_issue(issue, idx))

    stats, dangling = analyze_issues(issues)
    print_report(stats, dangling, all_errors)

    if args.sort and not all_errors:
        sorted_issues = sort_issues(issues)
        save_json(args.filepath, sorted_issues)
        print(f"정렬 완료 후 저장: {args.filepath}")

    if all_errors or dangling:
        sys.exit(1)


if __name__ == "__main__":
    main()
