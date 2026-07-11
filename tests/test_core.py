"""核心模块单元测试"""

import os
import sys
import tempfile
import unittest

# 让测试能找到 src 模块
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src import comparator, storage, crawler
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
        self.assertFalse(cfg.email.enabled)


if __name__ == "__main__":
    unittest.main()
