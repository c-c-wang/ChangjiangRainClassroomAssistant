import os

from PyQt5 import QtCore, QtGui, QtWidgets


class ProblemReviewDialog(QtWidgets.QDialog):
    def __init__(self, lessons, parent=None, selected_lesson_id=None):
        super().__init__(parent)
        self.lessons = list(lessons or [])
        self.selected_lesson_id = str(selected_lesson_id) if selected_lesson_id is not None else ""
        self.problem_details = []
        self.current_image_path = ""
        self.current_problem_id = ""
        self.setup_ui()
        self.load_lessons()

    def setup_ui(self):
        self.setWindowTitle("题目审阅")
        self.resize(1080, 720)
        self.setStyleSheet('background-color: rgb(255, 255, 255); font: 9pt "微软雅黑";')

        root_layout = QtWidgets.QVBoxLayout(self)

        toolbar_layout = QtWidgets.QHBoxLayout()
        toolbar_layout.addWidget(QtWidgets.QLabel("课程"))

        self.lesson_combo = QtWidgets.QComboBox(self)
        self.lesson_combo.currentIndexChanged.connect(self.refresh_problem_list)
        toolbar_layout.addWidget(self.lesson_combo, 1)

        self.refresh_btn = QtWidgets.QPushButton("刷新", self)
        self.refresh_btn.clicked.connect(self.refresh_problem_list)
        toolbar_layout.addWidget(self.refresh_btn)

        self.export_btn = QtWidgets.QPushButton("导出 Markdown", self)
        self.export_btn.clicked.connect(self.export_current_lesson)
        toolbar_layout.addWidget(self.export_btn)

        root_layout.addLayout(toolbar_layout)

        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal, self)

        left_widget = QtWidgets.QWidget(splitter)
        left_layout = QtWidgets.QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.addWidget(QtWidgets.QLabel("题目列表"))
        self.problem_list = QtWidgets.QListWidget(left_widget)
        self.problem_list.currentRowChanged.connect(self.show_problem_detail)
        left_layout.addWidget(self.problem_list)

        right_widget = QtWidgets.QWidget(splitter)
        right_layout = QtWidgets.QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)

        self.problem_meta_label = QtWidgets.QLabel("请选择题目", right_widget)
        self.problem_meta_label.setWordWrap(True)
        right_layout.addWidget(self.problem_meta_label)

        self.problem_body = QtWidgets.QTextBrowser(right_widget)
        self.problem_body.setPlaceholderText("题目正文")
        right_layout.addWidget(self.problem_body, 2)

        options_group = QtWidgets.QGroupBox("选项", right_widget)
        options_layout = QtWidgets.QVBoxLayout(options_group)
        self.options_list = QtWidgets.QListWidget(options_group)
        options_layout.addWidget(self.options_list)
        right_layout.addWidget(options_group, 1)

        answer_group = QtWidgets.QGroupBox("答案", right_widget)
        answer_layout = QtWidgets.QVBoxLayout(answer_group)
        answer_tip = QtWidgets.QLabel("每行一个答案，保存后将直接回写当前课程题库 JSON", answer_group)
        answer_tip.setWordWrap(True)
        answer_layout.addWidget(answer_tip)
        self.answer_edit = QtWidgets.QPlainTextEdit(answer_group)
        answer_layout.addWidget(self.answer_edit)
        self.save_btn = QtWidgets.QPushButton("保存答案", answer_group)
        self.save_btn.clicked.connect(self.save_current_answers)
        answer_layout.addWidget(self.save_btn)
        right_layout.addWidget(answer_group, 1)

        ppt_group = QtWidgets.QGroupBox("对应 PPT 页面", right_widget)
        ppt_layout = QtWidgets.QVBoxLayout(ppt_group)
        self.ppt_info_label = QtWidgets.QLabel("暂无 PPT 信息", ppt_group)
        self.ppt_info_label.setWordWrap(True)
        ppt_layout.addWidget(self.ppt_info_label)
        self.ppt_image_label = QtWidgets.QLabel("暂无 PPT 图片", ppt_group)
        self.ppt_image_label.setMinimumHeight(220)
        self.ppt_image_label.setAlignment(QtCore.Qt.AlignCenter)
        self.ppt_image_label.setStyleSheet("background-color: rgb(40, 40, 40); color: rgb(220, 220, 220);")
        ppt_layout.addWidget(self.ppt_image_label)
        right_layout.addWidget(ppt_group, 2)

        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 5)
        root_layout.addWidget(splitter, 1)

        button_box = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Close, parent=self)
        button_box.rejected.connect(self.reject)
        root_layout.addWidget(button_box)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.current_image_path:
            self.render_ppt_preview(self.current_image_path)

    def load_lessons(self):
        self.lesson_combo.blockSignals(True)
        self.lesson_combo.clear()
        selected_index = 0
        for index, lesson in enumerate(self.lessons):
            self.lesson_combo.addItem(f"{lesson.lessonname} ({lesson.lessonid})", str(lesson.lessonid))
            if self.selected_lesson_id and str(lesson.lessonid) == self.selected_lesson_id:
                selected_index = index
        self.lesson_combo.blockSignals(False)

        if self.lessons:
            self.lesson_combo.setCurrentIndex(selected_index)
            self.refresh_problem_list()
        else:
            self.problem_list.clear()
            self.clear_problem_detail("暂无正在监听的课程")

    def get_current_lesson(self):
        index = self.lesson_combo.currentIndex()
        if index < 0 or index >= len(self.lessons):
            return None
        return self.lessons[index]

    def clear_problem_detail(self, message):
        self.current_problem_id = ""
        self.current_image_path = ""
        self.problem_meta_label.setText(message)
        self.problem_body.setPlainText("")
        self.options_list.clear()
        self.answer_edit.setPlainText("")
        self.ppt_info_label.setText("暂无 PPT 信息")
        self.ppt_image_label.setPixmap(QtGui.QPixmap())
        self.ppt_image_label.setText("暂无 PPT 图片")

    def refresh_problem_list(self):
        lesson = self.get_current_lesson()
        self.problem_list.clear()
        self.problem_details = []
        if lesson is None:
            self.clear_problem_detail("暂无可用课程")
            return

        self.problem_details = lesson._list_problem_details()
        if not self.problem_details:
            self.clear_problem_detail("当前课程暂无题目")
            return

        selected_row = 0
        for index, detail in enumerate(self.problem_details):
            page_no = detail.get("page_no")
            body = str(detail.get("body", "") or "").replace("\n", " ").strip()
            title = f"第{page_no}页" if page_no is not None else "未知页"
            text = f"{title} | {detail.get('problem_id')} | {body[:36] or '无题目正文'}"
            item = QtWidgets.QListWidgetItem(text)
            item.setData(QtCore.Qt.UserRole, detail.get("problem_id"))
            self.problem_list.addItem(item)
            if self.current_problem_id and detail.get("problem_id") == self.current_problem_id:
                selected_row = index

        self.problem_list.setCurrentRow(selected_row)

    def show_problem_detail(self, row):
        if row < 0 or row >= len(self.problem_details):
            self.clear_problem_detail("请选择题目")
            return

        detail = self.problem_details[row]
        self.current_problem_id = detail.get("problem_id", "")
        page_no = detail.get("page_no")
        meta_lines = [
            f"题号: {detail.get('problem_id')}",
            f"题型: {detail.get('problem_type')}",
            f"PPT 页: {page_no if page_no is not None else '未知'}",
        ]
        self.problem_meta_label.setText("\n".join(meta_lines))

        body = str(detail.get("body", "") or "").strip()
        self.problem_body.setPlainText(body if body else "[无题目正文]")

        self.options_list.clear()
        for option in detail.get("options", []):
            if isinstance(option, dict):
                key = str(option.get("key", "")).strip()
                value = str(option.get("value", "")).strip()
                self.options_list.addItem(f"{key}: {value}" if key else value)
        if self.options_list.count() == 0:
            self.options_list.addItem("[无选项]")

        self.answer_edit.setPlainText("\n".join(detail.get("answers", [])))
        self.ppt_info_label.setText(detail.get("ppt_info_text", "暂无 PPT 信息"))
        self.render_ppt_preview(detail.get("ppt_image_path", ""))

    def render_ppt_preview(self, image_path):
        self.current_image_path = image_path if image_path and os.path.exists(image_path) else ""
        if self.current_image_path:
            pixmap = QtGui.QPixmap(self.current_image_path)
            if not pixmap.isNull():
                scaled = pixmap.scaled(self.ppt_image_label.size(), QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation)
                self.ppt_image_label.setPixmap(scaled)
                self.ppt_image_label.setText("")
                return

        self.ppt_image_label.setPixmap(QtGui.QPixmap())
        self.ppt_image_label.setText("暂无 PPT 图片")

    def save_current_answers(self):
        lesson = self.get_current_lesson()
        if lesson is None or not self.current_problem_id:
            QtWidgets.QMessageBox.warning(self, "提示", "请先选择题目")
            return

        answers = [line.strip() for line in self.answer_edit.toPlainText().splitlines() if line.strip()]
        lesson._set_problem_answers(self.current_problem_id, answers)
        self.refresh_problem_list()
        QtWidgets.QMessageBox.information(self, "保存成功", "答案已保存到当前课程题库")

    def export_current_lesson(self):
        lesson = self.get_current_lesson()
        if lesson is None:
            QtWidgets.QMessageBox.warning(self, "提示", "暂无可导出的课程")
            return

        export_dir = QtWidgets.QFileDialog.getExistingDirectory(self, "选择导出目录")
        if not export_dir:
            return

        try:
            markdown_path = lesson.export_problem_markdown(export_dir)
        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "导出失败", str(e))
            return

        QtWidgets.QMessageBox.information(self, "导出成功", f"已导出到:\n{markdown_path}")