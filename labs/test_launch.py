from django.test import TestCase
from .models import Lesson
from .expressions import compile_formula

class LaunchTest(TestCase):
    def test_catalog_and_levels(self):
        all_labs=Lesson.objects.all()
        self.assertEqual(all_labs.count(),100)
        self.assertEqual(len(set(all_labs.values_list('title',flat=True))),100)
        self.assertEqual(len(set(all_labs.values_list('level',flat=True))),3)
        for l in all_labs:
            with self.subTest(lab=l.slug):
                l.full_clean()
                self.assertTrue(l.test_prompt and l.challenge and l.law and l.equation)
                self.assertTrue(l.derivation and l.problem and l.transfer)
                if l.position>=32:
                    self.assertIsNotNone(compile_formula(l))
                    self.assertIn(l.y_label,l.problem)
                    self.assertIn(l.x_label,l.problem)

    def test_about_page_links(self):
        page=self.client.get('/')
        self.assertNotContains(page,"['about','About']")
        self.assertIn('<a href="#about">About</a>',page.content.decode().split('<footer id="foot22">')[1].split('</footer>')[0])
        self.assertContains(page,'www.jose-dom.com')
        self.assertContains(page,'resume/')
        self.assertContains(page,'Physics Notes')
        self.assertContains(page,'Flair Now')
        self.assertContains(page,'Record trial')
