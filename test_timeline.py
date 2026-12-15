import unittest
from timeline import Timeline


def row(i,source,title,**kw):
    return dict(id=str(i),source=source,title=title,date=f'2026-01-0{i}',project='Example',**kw)


class TimelineTests(unittest.TestCase):
    def setUp(self):
        self.items=[row(1,'A','Preço mensal de energia'),row(2,'B','Energia mensal e preço'),
                    row(3,'A','Outro título',parent='1'),row(4,'B','Outro tema',parent='1'),
                    row(5,'A','Energia mensal e preço',archived=True)]
        self.model=Timeline(self.items)

    def test_cross_provider_is_only_a_suggestion(self):
        rows=self.model.find(seed=0)
        self.assertEqual([i for i,_ in rows],[2,1,0])
        self.assertEqual(rows[0][1],'Vínculo registrado')
        self.assertTrue(rows[1][1].startswith('Sugestão'))

    def test_no_parent_from_wrong_profile(self):
        self.assertNotIn(3,self.model.edges[0])

    def test_ambiguous_ids(self):
        model=Timeline(self.items+self.items[:1])
        self.assertFalse(model.edges[2])

    def test_search_and_archive(self):
        self.assertEqual([i for i,_ in self.model.find('Preco energia',archived=True,reverse=False)],[0,1,4])

    def test_project_is_not_enough(self):
        self.assertNotIn(3,dict(self.model.find(seed=0)))

    def test_no_transitive_guess(self):
        model=Timeline([row(1,'A','Apple pear'),row(2,'B','Apple pear peach cherry'),
                        row(3,'C','Peach cherry')])
        self.assertNotIn(2,dict(model.find(seed=0)))

    def test_order_with_timezone_and_missing_date(self):
        self.items[0]['date']='2026-01-02T08:00:00-03:00'
        self.items[1]['date']='2026-01-02T10:00:00Z'
        self.items[2]['date']='unknown'
        model=Timeline(self.items[:3])
        self.assertEqual([i for i,_ in model.find()],[0,1,2])
        self.assertEqual([i for i,_ in model.find(reverse=False)],[1,0,2])

    def test_search_last_request(self):
        model=Timeline([row(1,'A','Title',last='Fatura de março')])
        self.assertEqual(len(model.find('marco')),1)

    def test_suggest_recurring_pair(self):
        self.assertIn('energia mensal',self.model.suggestions())
