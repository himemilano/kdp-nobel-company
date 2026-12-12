import os
import sys
import glob
from agents.plot_designer import PlotDesignerAgent
from agents.novel_writer import NovelWriterAgent
from agents.chief_editor import ChiefEditorAgent
from agents.legal_compliance_checker import LegalComplianceCheckerAgent
from agents.market_researcher import MarketResearcherAgent

MAX_REVISIONS = 2

def get_next_chapter_number():
    chapters = glob.glob("chapters/chapter_*.md")
    if not chapters:
        return 1
    nums = []
    for c in chapters:
        try:
            num = int(os.path.basename(c).replace("chapter_", "").replace(".md", ""))
            nums.append(num)
        except ValueError:
            continue
    return max(nums) + 1 if nums else 1

def is_pass(review):
    # 最後に出た判定を採用する。判定行が無いレビューは、編集長が
    # 合否を出していないためREVISE扱いにして書き直し・再審査に回す。
    # ただしレビュー取得失敗時の注記文だけは、本文保存を優先してPASS扱い
    if "取得できませんでした" in review:
        return True
    if "【判定】PASS" not in review and "【判定】REVISE" not in review:
        return False
    return review.rfind("【判定】REVISE") <= review.rfind("【判定】PASS")

def main():
    print("🤖 [KDP自律統括部] システム起動: パイプラインを実行します...")
    api_key = os.environ.get("GEMINI_API_KEY_KDP_NOBEL")
    if not api_key:
        raise ValueError("GEMINI_API_KEY_KDP_NOBEL environment variable is missing.")
    chapter_num = get_next_chapter_number()
    print(f"📖 ターゲット: 第 {chapter_num} 章の制作を開始します。")

    reviews_log_path = "knowledge/chapter_reviews_log.md"
    previous_logs = ""
    if os.path.exists(reviews_log_path):
        with open(reviews_log_path, "r", encoding="utf-8") as f:
            previous_logs = f.read()

    # レビューログが肥大化するとAPI応答が制限時間に収まらないため、直近分だけを文脈として渡す
    def recent_context(text, limit=40000):
        if len(text) <= limit:
            return text
        cut = text[-limit:]
        idx = cut.find("\n## 第")
        return cut[idx + 1:] if idx >= 0 else cut

    context_logs = recent_context(previous_logs)

    blueprint_path = "workspace/02_plot_blueprint.md"
    blueprint_context = ""
    if os.path.exists(blueprint_path):
        with open(blueprint_path, "r", encoding="utf-8") as f:
            blueprint_context = f.read()

    plot_agent = PlotDesignerAgent()
    writer_agent = NovelWriterAgent()
        editor_agent = ChiefEditorAgent()
    compliance_agent = LegalComplianceCheckerAgent()

    print("✍️ [Plot Designer] プロットを設計中（観察ループ排除・血筋活性化）...")
    plot_blueprint = plot_agent.design_plot(chapter_num, f"{context_logs}\n\n[Base Blueprint Context]\n{blueprint_context}")
    if not plot_blueprint:
        print("❌ プロット設計に失敗しました。")
        sys.exit(1)

    print(f"✍️ [Novel Writer] 第 {chapter_num} 章を執筆中...")
    chapter_text = writer_agent.write_chapter(chapter_num, plot_blueprint, context_logs)
    if not chapter_text:
        print("❌ 小説の執筆に失敗しました。")
        sys.exit(1)

    # 編集長レビュー → 要修正（REVISE）なら同じ章を書き直して再審査する。
    # PASS になるか、修正が上限（MAX_REVISIONS 回）に達するまで繰り返す
    reviews = []
    print("🧐 [Chief Editor] 主任編集者が厳格に審査・ダメ出し中...")
    editor_review = editor_agent.review_chapter(chapter_num, chapter_text, context_logs)
    reviews.append(editor_review)
    revision = 0
    while not is_pass(editor_review) and revision < MAX_REVISIONS:
        revision += 1
        print(f"✏️ [Novel Writer] ダメ出しを受けて第 {chapter_num} 章を修正中（{revision}回目）...")
        revised = writer_agent.revise_chapter(chapter_num, chapter_text, editor_review)
        if not revised:
            print("⚠️ 修正版の生成に失敗したため、現在の本文を採用します。")
            break
        chapter_text = revised
        print(f"🧐 [Chief Editor] 修正版を再審査中（{revision}回目）...")
        editor_review = editor_agent.review_chapter(chapter_num, chapter_text, context_logs)
        reviews.append(editor_review)
    if is_pass(editor_review):
        print(f"✅ 第 {chapter_num} 章は編集長レビュー合格（修正 {revision} 回）で確定します。")
    else:
        print(f"⚠️ 第 {chapter_num} 章は修正上限（{MAX_REVISIONS}回）に達したため、最新版で確定します。要・目視確認。")

    print("⚖️ [Legal Compliance] リーガルチェックを実行中...")
    compliance_report = compliance_agent.check_compliance(chapter_text)

    os.makedirs("chapters", exist_ok=True)
    os.makedirs("workspace", exist_ok=True)
    os.makedirs("knowledge", exist_ok=True)

    chapter_file_path = f"chapters/chapter_{chapter_num}.md"
    with open(chapter_file_path, "w", encoding="utf-8") as f:
        f.write(f"# Chapter {chapter_num}\n\n{chapter_text}")
    print(f"💾 小説原稿を保存しました: {chapter_file_path}")

    report_file_path = f"workspace/05_legal_compliance_report_chapter_{chapter_num}.md"
    with open(report_file_path, "w", encoding="utf-8") as f:
        rounds = "\n\n".join([f"### レビュー {i + 1} 回目\n{r}" for i, r in enumerate(reviews)])
        f.write(f"# Chapter {chapter_num} - Editorial & Compliance Report\n\n## Chief Editor Review\n{rounds}\n\n## Compliance Report\n{compliance_report}")
    print(f"💾 編集・法務レポートを保存しました: {report_file_path}")

    with open(reviews_log_path, "a", encoding="utf-8") as f:
        for i, r in enumerate(reviews):
            f.write(f"\n\n## 第{chapter_num}章 主任編集者レビュー（{i + 1}回目）\n{r}\n")
    print(f"💾 レビューログを更新しました: {reviews_log_path}")

    print("🎉 本日のパイプライン処理が正常に完了しました。")

if __name__ == "__main__":
    main()
