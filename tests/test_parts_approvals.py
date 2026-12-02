"""Admin-wide approvals and manager branch boundaries, using fictional stock."""
import sqlite3
import test_virtual_office as office

class TestPartsApprovals(office.fixtures.ApiTestCase):
    request = office.TestVirtualOffice.request

    def setUp(self):
        super().setUp()
        self.tokens = []
        self.mutate("INSERT INTO Users(user_id,username,password,role,name,is_active) VALUES(99,'approval-admin','fake','admin','Approval Admin',1)")
        for lid, tid, note in [(1,102,'PENDING_BRANCH_A'),(2,108,'PENDING_BRANCH_B')]:
            self.mutate("INSERT INTO Service_Logs(log_id,ticket_id,part_sku_used,quantity_used,approval_status,tech_notes,created_at) VALUES(?,?,'FAKE-SKU-1',2,'pending',?,'2026-12-02')",(lid,tid,note))

    def tearDown(self):
        for token in self.tokens:
            office.app.SESSIONS.pop(token,None)
        super().tearDown()

    def state(self):
        c=sqlite3.connect(self.path)
        try:
            return c.execute('SELECT approval_status FROM Service_Logs ORDER BY log_id').fetchall(),c.execute("SELECT stock_quantity FROM Spare_Parts WHERE part_sku='FAKE-SKU-1'").fetchone()[0]
        finally:c.close()

    def test_admin_lists_all_branches_and_can_approve_then_repeat_without_double_deduction(self):
        status,_,html=self.request('/manager/approvals')
        self.assertEqual(status,200)
        self.assertIn('PENDING_BRANCH_A',html)
        self.assertIn('PENDING_BRANCH_B',html)
        self.assertIn('Test Branch B',html)
        self.assertEqual(self.request('/manager/approvals/2/approve',method='POST')[0],302)
        self.assertEqual(self.state(),([('pending',),('approved',)],8))
        self.request('/manager/approvals/2/approve',method='POST')
        self.assertEqual(self.state()[1],8)
        self.assertNotIn('PENDING_BRANCH_B',self.request('/manager/approvals')[2])

    def test_manager_keeps_branch_scope_for_list_and_post(self):
        html=self.request('/manager/approvals',user_id=21)[2]
        self.assertIn('PENDING_BRANCH_A',html)
        self.assertNotIn('PENDING_BRANCH_B',html)
        self.assertEqual(self.request('/manager/approvals/2/approve',user_id=21,method='POST')[0],403)
        self.assertEqual(self.state()[1],10)
        self.assertEqual(self.request('/manager/approvals/1/approve',user_id=21,method='POST')[0],302)
        self.assertEqual(self.state()[1],8)

    def test_reject_csrf_and_disallowed_roles(self):
        self.assertEqual(self.request('/manager/approvals/1/approve',method='POST',csrf=False)[0],403)
        for uid in [11,12,20]:
            self.assertEqual(self.request('/manager/approvals',user_id=uid)[0],403)
            self.assertEqual(self.request('/manager/approvals/1/approve',user_id=uid,method='POST')[0],403)
        self.assertEqual(self.request('/manager/approvals/1/reject',method='POST')[0],302)
        self.assertEqual(self.state(),([('rejected',),('pending',)],10))

    def test_unbound_manager_has_no_pending_list(self):
        self.mutate('UPDATE Users SET center_id=NULL WHERE user_id=21')
        html=self.request('/manager/approvals',user_id=21)[2]
        self.assertNotIn('PENDING_BRANCH_A',html)
        self.assertNotIn('PENDING_BRANCH_B',html)
