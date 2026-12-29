"""Static guards only; do not replace HTTP/database integration tests."""
import ast
import pathlib
import unittest

SOURCE = pathlib.Path(__file__).resolve().parents[2] / 'app/routers/cardiometabolico.py'

class AlertSourceTests(unittest.TestCase):
    def setUp(self):
        self.source = SOURCE.read_text()
        self.tree = ast.parse(self.source)
        self.route = next(n for n in self.tree.body if isinstance(n, ast.FunctionDef) and n.name == 'alertas_cardiometabolico')
        self.body = ast.get_source_segment(self.source, self.route)

    def test_authenticated_dependency(self):
        args = dict(zip([a.arg for a in self.route.args.args][-len(self.route.args.defaults):], self.route.args.defaults))
        self.assertEqual(ast.unparse(args['usuario']), 'Depends(get_usuario_atual)')

    def test_authorization_precedes_clinical_query(self):
        self.assertLess(self.body.index('list_patients(db, usuario, "CARDIO")'), self.body.index('db.execute'))
        self.assertIn('if not patient_ids:', self.body)

    def test_bound_scope_and_legacy_boundary(self):
        self.assertIn('AND p.id IN :patient_ids', self.body)
        self.assertIn('bindparam("patient_ids", expanding=True)', self.body)
        self.assertIn('contexto_assistencial_id IS NULL', self.body)

    def test_no_new_admin_exception(self):
        self.assertNotIn('ADMIN', self.body)
        self.assertNotIn('except', self.body)

if __name__ == '__main__':
    unittest.main()
