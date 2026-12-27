import unittest,tempfile,sqlite3
from pathlib import Path
from core import scan,duplicates,catalog
class Tests(unittest.TestCase):
 def setUp(self):
    t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.p=Path(t.name);self.a=self.p/'a';self.b=self.p/'b';self.a.mkdir();self.b.mkdir();self.db=self.p/'cat.sqlite'
 def test_complete(self):
    (self.a/'f').write_text('hello');self.assertIn('Complete',scan(self.db,self.a,'A'));self.assertIn('1 files',catalog(self.db))
 def test_duplicates_unplugged(self):
    (self.a/'x').write_bytes(b'abc');(self.b/'y').write_bytes(b'abc')
    scan(self.db,self.a,'A');scan(self.db,self.b,'B');self.a.rename(self.p/'unplugged')
    r=duplicates(self.db);self.assertIn('A [scan',r);self.assertIn('B [scan',r)
 def test_resume(self):
    (self.a/'a').write_text('1');(self.a/'b').write_text('2')
    calls=[0]
    def cancel():calls[0]+=1;return calls[0]>3
    self.assertIn('Interrupted',scan(self.db,self.a,'A',cancel))
    r=scan(self.db,self.a,'A');self.assertIn('1 reused',r);self.assertIn('2 files',r)
 def test_inside(self):
    with self.assertRaises(ValueError):scan(self.a/'bad.sqlite',self.a,'A')
 def test_same_label_latest(self):
    (self.a/'x').write_text('old');(self.b/'x').write_text('old')
    scan(self.db,self.a,'A');scan(self.db,self.b,'B');(self.a/'x').write_text('new');scan(self.db,self.a,'A')
    self.assertIn('No cross-drive duplicates',duplicates(self.db))
 def test_partial_excluded(self):
    (self.a/'x').write_text('old');scan(self.db,self.a,'A',lambda:True)
    self.assertIn('partial',catalog(self.db));self.assertIn('No cross-drive duplicates',duplicates(self.db))
