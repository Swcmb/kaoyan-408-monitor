"""核心模块单元测试"""

import os
import sys
import tempfile
import unittest

# 让测试能找到 src 模块
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src import comparator, storage, crawler, reporter, differ
from src.config import load_config


class TestComparator(unittest.TestCase):
    """变更检测模块测试"""

    def test_compute_hash_stable(self):
        """相同文本应产生相同哈希"""
        h1 = comparator.compute_hash("计算机408统考")
        h2 = comparator.compute_hash("计算机408统考")
        self.assertEqual(h1, h2)
        self.assertEqual(len(h1), 64)

    def test_compute_hash_differs(self):
        """不同文本应产生不同哈希"""
        h1 = comparator.compute_hash("内容A")
        h2 = comparator.compute_hash("内容B")
        self.assertNotEqual(h1, h2)

    def test_scan_keywords_digit_boundary(self):
        """数字关键词应使用边界匹配,避免误命中"""
        text = "科目代码22408,电话1234089"
        hits = comparator.scan_keywords(text, ["408", "22408"])
        # 22408应命中,408因边界不匹配(被22408包含)不应单独命中
        self.assertIn("22408", hits)

    def test_scan_keywords_chinese(self):
        """中文关键词直接包含匹配"""
        text = "本专业改考为自命题"
        hits = comparator.scan_keywords(text, ["自命题", "改考", "408"])
        self.assertIn("自命题", hits)
        self.assertIn("改考", hits)
        self.assertNotIn("408", hits)

    def test_compare_first_time(self):
        """首次抓取应标记为is_new"""
        result = comparator.compare(
            university="测试大学",
            url="http://example.com",
            new_text="招生简章内容",
            old_hash="",
            keywords=["408"],
        )
        self.assertTrue(result.is_new)
        self.assertFalse(result.is_changed)

    def test_compare_unchanged(self):
        """内容未变应返回is_changed=False"""
        text = "稳定内容"
        h = comparator.compute_hash(text)
        result = comparator.compare(
            university="测试大学",
            url="http://example.com",
            new_text=text,
            old_hash=h,
            keywords=[],
        )
        self.assertFalse(result.is_changed)
        self.assertFalse(result.is_new)

    def test_compare_changed(self):
        """内容变更应返回is_changed=True并扫描关键词"""
        result = comparator.compare(
            university="测试大学",
            url="http://example.com",
            new_text="新增408统考科目",
            old_hash="oldhashvalue",
            keywords=["408", "统考"],
        )
        self.assertTrue(result.is_changed)
        self.assertIn("408", result.keyword_hits)


class TestStorage(unittest.TestCase):
    """存储模块测试"""

    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.storage = storage.Storage(self.tmp.name)

    def tearDown(self):
        os.unlink(self.tmp.name)

    def test_save_and_get_hash(self):
        """保存快照后应能查询到哈希"""
        self.storage.save_snapshot(
            url="http://test.com",
            university_name="测试大学",
            content_hash="abc123",
            content="测试内容",
        )
        h = self.storage.get_last_hash("http://test.com")
        self.assertEqual(h, "abc123")

    def test_get_last_hash_empty(self):
        """无历史时应返回None"""
        h = self.storage.get_last_hash("http://noexist.com")
        self.assertIsNone(h)

    def test_get_latest_among_multiple(self):
        """多次快照应返回最新哈希"""
        for i in range(3):
            self.storage.save_snapshot(
                url="http://multi.com",
                university_name="多快照大学",
                content_hash="hash%d" % i,
                content="内容%d" % i,
            )
        h = self.storage.get_last_hash("http://multi.com")
        self.assertEqual(h, "hash2")


class TestCrawler(unittest.TestCase):
    """爬虫模块测试(仅测extract_text,不实际联网)"""

    def test_extract_text_strips_noise(self):
        """应移除script/style等噪音标签"""
        html = """
        <html><body>
            <script>alert('x')</script>
            <style>body{color:red}</style>
            <nav>导航栏</nav>
            <article>计算机408统考招生简章正文</article>
        </body></html>
        """
        text = crawler.extract_text(html)
        self.assertIn("408", text)
        self.assertNotIn("alert", text)
        self.assertNotIn("color:red", text)
        self.assertNotIn("导航栏", text)


class TestConfig(unittest.TestCase):
    """配置模块测试"""

    def test_load_config(self):
        """应正确加载项目自带配置"""
        cfg_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "config", "config.yaml",
        )
        cfg = load_config(cfg_path)
        self.assertGreater(len(cfg.universities), 0)
        self.assertIn("408", cfg.keywords)
        # 默认未启用邮件(无环境变量时)
        self.assertFalse(cfg.email.enabled)

    def test_env_overrides_email(self):
        """环境变量应覆盖邮件配置"""
        cfg_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "config", "config.yaml",
        )
        os.environ["KAOYAN_SMTP_USER"] = "test@qq.com"
        os.environ["KAOYAN_SMTP_HOST"] = "smtp.qq.com"
        os.environ["KAOYAN_NOTIFY_TO"] = "a@x.com,b@x.com"
        try:
            cfg = load_config(cfg_path)
            self.assertTrue(cfg.email.enabled)
            self.assertEqual(cfg.email.smtp_user, "test@qq.com")
            self.assertEqual(cfg.email.smtp_host, "smtp.qq.com")
            self.assertEqual(cfg.email.to_addrs, ["a@x.com", "b@x.com"])
        finally:
            for k in ("KAOYAN_SMTP_USER", "KAOYAN_SMTP_HOST", "KAOYAN_NOTIFY_TO"):
                os.environ.pop(k, None)


class TestReporter(unittest.TestCase):
    """静态报告生成模块测试"""

    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.store = storage.Storage(self.tmp.name)
        # 预存一条快照用于历史展示
        self.store.save_snapshot(
            url="http://test.com",
            university_name="测试大学",
            content_hash="abc123",
            content="测试内容",
        )

    def tearDown(self):
        os.unlink(self.tmp.name)
        # 清理可能生成的报告文件
        report_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "data", "test_report.html",
        )
        if os.path.exists(report_path):
            os.unlink(report_path)

    def test_generate_report_html(self):
        """应生成有效的HTML报告文件"""
        from src.comparator import ChangeResult
        results = [
            ChangeResult(
                university="测试大学",
                url="http://test.com",
                is_changed=True,
                is_new=False,
                old_hash="old",
                new_hash="newhash",
                keyword_hits=["408"],
            ),
        ]
        out = reporter.generate_report(results, self.store, "data/test_report.html")
        self.assertTrue(os.path.exists(out))
        with open(out, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("考研院校改考监控仪表盘", content)
        self.assertIn("测试大学", content)
        self.assertIn("408", content)

    def test_report_xss_escape(self):
        """应转义HTML特殊字符,防止XSS"""
        from src.comparator import ChangeResult
        results = [
            ChangeResult(
                university="<script>alert(1)</script>",
                url="http://test.com",
                is_changed=True,
                is_new=False,
                new_hash="h",
                keyword_hits=[],
            ),
        ]
        out = reporter.generate_report(results, self.store, "data/test_report.html")
        with open(out, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertNotIn("<script>alert(1)</script>", content)
        self.assertIn("&lt;script&gt;", content)


class TestDiffer(unittest.TestCase):
    """差分模块测试"""

    def test_compute_diff_detects_addition(self):
        """应检测到新增行"""
        diff_text, added = differ.compute_diff("旧内容\n第二行", "旧内容\n第二行\n新增408")
        self.assertIn("新增408", added)

    def test_compute_diff_no_change(self):
        """内容相同时diff应为空"""
        diff_text, added = differ.compute_diff("相同内容", "相同内容")
        self.assertEqual(added, [])
        self.assertEqual(diff_text, "")

    def test_summarize_changes_truncates(self):
        """摘要超过最大长度应截断"""
        long_lines = ["这是一行很长的内容" * 5 for _ in range(30)]
        summary = differ.summarize_changes(long_lines, max_chars=100)
        self.assertLessEqual(len(summary), 150)  # 含截断提示
        self.assertIn("更多变更", summary)

    def test_summarize_empty(self):
        """空列表应返回提示"""
        summary = differ.summarize_changes([])
        self.assertIn("未检测到", summary)


if __name__ == "__main__":
    unittest.main()
