import json
import os
import shutil


class LessonBaseMixin:
    def _log_debug(self, message):
        if self.debug_mode:
            self.add_message(f"[DEBUG] {message}", 0)

    def _normalize_problem_id(self, problem_id):
        if problem_id is None:
            return None
        return str(problem_id)

    def _resolve_problem_id(self, source, fallback=None):
        if isinstance(source, dict):
            for key in ("problemId", "sid", "problemid", "id", "prob"):
                if key in source and source[key] is not None:
                    return self._normalize_problem_id(source[key])
        if fallback is not None:
            return self._normalize_problem_id(fallback)
        return None

    def _format_limit_text(self, limit):
        if limit is None:
            return "请尽快查看"
        try:
            limit_int = int(limit)
        except (TypeError, ValueError):
            return "请尽快查看"
        if limit_int == -1:
            return "不限时"
        if limit_int < 0:
            return "即将截止"
        return f"剩余约{limit_int}秒"

    def _safe_lesson_name(self):
        safe_name = "".join([c for c in str(self.lessonname) if c.isalnum() or c in (" ", "-", "_")]).strip()
        if not safe_name:
            safe_name = f"Lesson_{self.lessonid}"
        return safe_name

    def _load_problem_store(self):
        try:
            if os.path.exists(self.problem_store_path):
                with open(self.problem_store_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception as e:
            self._log_debug(f"读取题库文件失败: {e}")
        return {}

    def _save_problem_store(self):
        try:
            with open(self.problem_store_path, "w", encoding="utf-8") as f:
                json.dump(self.problem_store, f, ensure_ascii=False, indent=4)
        except Exception as e:
            self._log_debug(f"保存题库文件失败: {e}")

    def _emit_problem_snapshot(self, problem_id):
        if not hasattr(self.main_ui, "on_problem_snapshot"):
            return

        normalized_id = self._normalize_problem_id(problem_id)
        if not normalized_id:
            return

        problem_data = self.problem_cache.get(normalized_id)
        if not isinstance(problem_data, dict):
            problem_data = self.problem_store.get(normalized_id, {})

        page_no = self.problem_page_map.get(normalized_id)
        try:
            self.main_ui.on_problem_snapshot(
                self.lessonid,
                self.lessonname,
                normalized_id,
                problem_data,
                page_no=page_no,
            )
        except TypeError:
            try:
                self.main_ui.on_problem_snapshot(self.lessonid, self.lessonname, normalized_id, problem_data)
            except Exception:
                pass
        except Exception:
            pass

    def _upsert_problem_store(self, problem_id, problem):
        if not isinstance(problem, dict):
            return

        old_item = self.problem_store.get(problem_id, {})
        old_answers = old_item.get("answers", []) if isinstance(old_item, dict) else []
        new_answers = problem.get("answers", [])
        if not isinstance(new_answers, list):
            new_answers = []
        if not new_answers and old_answers:
            new_answers = old_answers

        item = {
            "problemId": problem_id,
            "problemType": problem.get("problemType", 1),
            "body": problem.get("body", ""),
            "options": problem.get("options", []),
            "answers": new_answers,
            "limit": problem.get("limit", 0),
            "sendTime": problem.get("sendTime", 0),
            "result": problem.get("result"),
        }
        self.problem_store[problem_id] = item

    def _coerce_answers_list(self, answers):
        if answers is None:
            return []
        if isinstance(answers, list):
            return [str(item) for item in answers if str(item).strip()]
        text = str(answers).strip()
        return [text] if text else []

    def _set_problem_answers(self, problem_id, answers):
        normalized_id = self._normalize_problem_id(problem_id)
        if not normalized_id:
            return

        normalized_answers = self._coerce_answers_list(answers)

        if normalized_id in self.problem_cache and isinstance(self.problem_cache[normalized_id], dict):
            self.problem_cache[normalized_id]["answers"] = normalized_answers

        item = self.problem_store.get(normalized_id)
        if not isinstance(item, dict):
            item = {
                "problemId": normalized_id,
                "problemType": 1,
                "body": "",
                "options": [],
            }
            self.problem_store[normalized_id] = item
        item["answers"] = normalized_answers
        self._save_problem_store()
        self._emit_problem_snapshot(problem_id)

    def _get_problem_snapshot(self, problem_id):
        normalized_id = self._normalize_problem_id(problem_id)
        if not normalized_id:
            return None

        store_item = self.problem_store.get(normalized_id)
        cache_item = self.problem_cache.get(normalized_id)
        if not isinstance(store_item, dict) and not isinstance(cache_item, dict):
            return None

        merged = {}
        if isinstance(store_item, dict):
            merged.update(store_item)
        if isinstance(cache_item, dict):
            merged.update(cache_item)

        merged["problemId"] = normalized_id
        merged["answers"] = self._coerce_answers_list(merged.get("answers", []))

        options = merged.get("options", [])
        if not isinstance(options, list):
            merged["options"] = []

        return merged

    def _build_problem_detail(self, problem_id):
        snapshot = self._get_problem_snapshot(problem_id)
        if not isinstance(snapshot, dict):
            return None

        normalized_id = snapshot["problemId"]
        presentation_id = self.problem_presentation_map.get(normalized_id)
        page_no = self.problem_page_map.get(normalized_id)

        image_path = ""
        if presentation_id is not None and page_no is not None:
            try:
                image_path = self._ensure_slide_image(presentation_id, page_no)
            except Exception as e:
                self._log_debug(f"读取题目 {normalized_id} PPT 图片失败: {e}")
                image_path = ""

        has_ppt_context = presentation_id is not None and page_no is not None
        has_ppt_image = bool(image_path)

        return {
            "problem_id": normalized_id,
            "problem": snapshot,
            "body": str(snapshot.get("body", "") or ""),
            "options": snapshot.get("options", []),
            "answers": snapshot.get("answers", []),
            "result": snapshot.get("result"),
            "limit": snapshot.get("limit"),
            "send_time": snapshot.get("sendTime", 0),
            "problem_type": snapshot.get("problemType", 1),
            "presentation_id": presentation_id,
            "page_no": page_no,
            "ppt_image_path": image_path,
            "ppt_info_text": f"{self.lessonname} | PPT {presentation_id} | 第{page_no}页" if has_ppt_context else "未找到对应的 PPT 页面",
            "has_ppt_context": has_ppt_context,
            "has_ppt_image": has_ppt_image,
            "ppt_missing_reason": "" if has_ppt_image else ("missing-image" if has_ppt_context else "missing-page-map"),
        }

    def _list_problem_details(self):
        details = []
        for problem_id in self.problem_store.keys():
            detail = self._build_problem_detail(problem_id)
            if detail:
                details.append(detail)

        for problem_id in self.problem_cache.keys():
            if any(item["problem_id"] == str(problem_id) for item in details):
                continue
            detail = self._build_problem_detail(problem_id)
            if detail:
                details.append(detail)

        details.sort(key=lambda item: (
            item.get("send_time") or 0,
            item.get("page_no") if item.get("page_no") is not None else 10 ** 9,
            item.get("problem_id", ""),
        ))
        return details

    def _copy_problem_export_image(self, detail, assets_dir):
        image_path = detail.get("ppt_image_path", "")
        if not image_path or not os.path.exists(image_path):
            return ""

        _, ext = os.path.splitext(image_path)
        if not ext:
            ext = ".jpg"
        target_name = f"problem_{detail.get('problem_id')}_page_{detail.get('page_no') or 'unknown'}{ext}"
        target_path = os.path.join(assets_dir, target_name)
        if os.path.abspath(image_path) != os.path.abspath(target_path):
            shutil.copyfile(image_path, target_path)
        return target_name

    def export_problem_markdown(self, export_dir):
        export_dir = os.path.abspath(str(export_dir or "").strip())
        if not export_dir:
            raise ValueError("导出目录不能为空")

        os.makedirs(export_dir, exist_ok=True)
        details = self._list_problem_details()

        safe_name = self._safe_lesson_name().replace(" ", "_")
        base_name = f"{safe_name}_{self.lessonid}"
        markdown_path = os.path.join(export_dir, f"{base_name}.md")
        assets_dir = os.path.join(export_dir, f"{base_name}_assets")
        os.makedirs(assets_dir, exist_ok=True)

        lines = [
            f"# {self.lessonname} 题目导出",
            "",
            f"- 课程 ID: {self.lessonid}",
            f"- 导出题目数: {len(details)}",
            "",
        ]

        for index, detail in enumerate(details, start=1):
            problem = detail.get("problem", {})
            lines.append(f"## {index}. 题目 {detail.get('problem_id')}")
            lines.append("")
            lines.append(f"- 题型: {detail.get('problem_type')}")
            lines.append(f"- PPT: {detail.get('ppt_info_text')}")
            lines.append("")

            body = str(detail.get("body", "") or "").strip()
            lines.append("### 题目")
            lines.append(body if body else "[无题目正文]")
            lines.append("")

            lines.append("### 选项")
            options = detail.get("options", [])
            if isinstance(options, list) and options:
                for option in options:
                    if isinstance(option, dict):
                        key = str(option.get("key", "")).strip()
                        value = str(option.get("value", "")).strip()
                        lines.append(f"- {key}: {value}" if key else f"- {value}")
            else:
                lines.append("- [无选项]")
            lines.append("")

            lines.append("### 答案")
            answers = detail.get("answers", [])
            if answers:
                for answer in answers:
                    lines.append(f"- {answer}")
            else:
                lines.append("- [暂无答案]")
            lines.append("")

            lines.append("### PPT 截图")
            asset_name = self._copy_problem_export_image(detail, assets_dir)
            if asset_name:
                lines.append(f"![题目 {detail.get('problem_id')} 对应 PPT](./{os.path.basename(assets_dir)}/{asset_name})")
            else:
                missing_reason = detail.get("ppt_missing_reason")
                if missing_reason == "missing-image":
                    lines.append("[缺少 PPT 图片缓存]")
                else:
                    lines.append("[未找到对应的 PPT 页面]")
            lines.append("")

            result = problem.get("result")
            if result not in (None, "", [], {}):
                lines.append("### 作答结果")
                if isinstance(result, (dict, list)):
                    lines.append(json.dumps(result, ensure_ascii=False, indent=2))
                else:
                    lines.append(str(result))
                lines.append("")

        with open(markdown_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines).strip() + "\n")

        return markdown_path

    def _mark_problem_answered(self, problem_id, result=None):
        normalized_id = self._normalize_problem_id(problem_id)
        if not normalized_id:
            return

        self.answered_problems.add(normalized_id)
        if normalized_id in self.problem_cache and isinstance(self.problem_cache[normalized_id], dict):
            self.problem_cache[normalized_id]["result"] = result if result is not None else self.problem_cache[normalized_id].get("result")
        if normalized_id in self.problem_store and isinstance(self.problem_store[normalized_id], dict):
            if result is not None:
                self.problem_store[normalized_id]["result"] = result
        self._save_problem_store()
        self._emit_problem_snapshot(normalized_id)

    def _is_problem_answered(self, problem_id):
        normalized_id = self._normalize_problem_id(problem_id)
        if not normalized_id:
            return False

        if normalized_id in self.answered_problems:
            return True

        def is_answered_item(item):
            if not isinstance(item, dict):
                return False
            result = item.get("result")
            if result not in (None, "", [], {}):
                return True
            for key in ("myAnswer", "myanswer", "answered", "isAnswered"):
                value = item.get(key)
                if value:
                    return True
            return False

        if is_answered_item(self.problem_cache.get(normalized_id)):
            self.answered_problems.add(normalized_id)
            return True
        if is_answered_item(self.problem_store.get(normalized_id)):
            self.answered_problems.add(normalized_id)
            return True

        return False

    def _notify_problem_result(self, problem_id, result):
        normalized_id = self._normalize_problem_id(problem_id)
        if not normalized_id:
            return
        if result in (None, "", [], {}):
            return

        signature = json.dumps(result, ensure_ascii=False, sort_keys=True) if isinstance(result, (dict, list)) else str(result)
        if self.result_notified.get(normalized_id) == signature:
            return
        self.result_notified[normalized_id] = signature

        self._mark_problem_answered(normalized_id, result=result)
