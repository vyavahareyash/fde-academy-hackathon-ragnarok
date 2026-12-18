"""Read-only access to the claims database. Opened with mode=ro and an authorizer that denies everything but
reading, so no code path (and no model output) can change it. Only the parameterised queries below exist."""
import glob
import os
import sqlite3

OPEN_EXCLUDED = ("settled", "rejected")
_ALLOWED = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}


def _authorizer(action, *args):
    return sqlite3.SQLITE_OK if action in _ALLOWED else sqlite3.SQLITE_DENY


class DB:
    def __init__(self, path):
        self.path = path
        self._con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, check_same_thread=False)
        self._con.row_factory = sqlite3.Row
        self._con.set_authorizer(_authorizer)

    @classmethod
    def find(cls, data_dir):
        paths = sorted(glob.glob(os.path.join(data_dir, "database", "*.db")))
        return cls(paths[0]) if paths else None

    def _all(self, sql, args=()):
        return [dict(r) for r in self._con.execute(sql, args).fetchall()]

    def _one(self, sql, args=()):
        r = self._all(sql, args)
        return r[0] if r else None

    def claim(self, claim_no):
        return self._one("SELECT * FROM claims WHERE claim_no = ?", (claim_no,))

    def policy(self, policy_no):
        return self._one("SELECT * FROM policies WHERE policy_no = ?", (policy_no,))

    def customer(self, customer_id):
        return self._one("SELECT * FROM customers WHERE customer_id = ?", (customer_id,))

    def items(self, claim_no):
        return self._all("SELECT * FROM claim_items WHERE claim_no = ? ORDER BY item_id", (claim_no,))

    def surveys(self, claim_no):
        return self._all("SELECT * FROM surveys WHERE claim_no = ? ORDER BY survey_date", (claim_no,))

    def payments(self, claim_no):
        return self._all("SELECT * FROM payments WHERE claim_no = ? ORDER BY paid_on", (claim_no,))

    def grievances(self, claim_no):
        return self._all("SELECT * FROM grievances WHERE claim_no = ? ORDER BY raised_on", (claim_no,))

    def garage(self, garage_id):
        return self._one("SELECT * FROM garages WHERE garage_id = ?", (garage_id,))

    def claims_on_policy(self, policy_no):
        return self._all("SELECT * FROM claims WHERE policy_no = ? ORDER BY intimation_date, claim_no", (policy_no,))

    def claims_of_customer(self, customer_id, open_only=False):
        sql = ("SELECT c.* FROM claims c JOIN policies p ON p.policy_no = c.policy_no WHERE p.customer_id = ?")
        if open_only:
            sql += f" AND c.status NOT IN ({','.join('?' * len(OPEN_EXCLUDED))})"
        return self._all(sql + " ORDER BY c.intimation_date DESC", (customer_id, *(OPEN_EXCLUDED if open_only else ())))

    def count_claims(self, status=None, city=None, fraud=False):
        return self.aggregate_claims("count", status=status, city=city, fraud=fraud)

    AGG = {"count": "COUNT(*)", "sum": "SUM", "avg": "AVG", "max": "MAX", "min": "MIN"}
    COLUMN = {"estimate": "estimate_amount", "payable": "payable_amount",
              "paid": "(SELECT SUM(amount) FROM payments p WHERE p.claim_no = claims.claim_no)"}

    def aggregate_claims(self, agg="count", column="payable", status=None, city=None, fraud=False, cause=None,
                         over=None, under=None, claim_nos=None):
        """COUNT/SUM/AVG/MAX/MIN over claims. agg and column come only from the fixed tables above."""
        col = self.COLUMN[column]
        what = self.AGG[agg] if agg == "count" else f"{self.AGG[agg]}({col})"
        sql, args = f"SELECT {what} AS n FROM claims WHERE 1=1" + (" AND fraud_flag = 1" if fraud else ""), []
        for cond, val in (("status = ?", status), ("lower(loss_city) = lower(?)", city), ("cause LIKE ?", cause),
                          (f"{col} > ?", over), (f"{col} < ?", under)):
            if val is not None:
                sql += f" AND {cond}"; args.append(val)
        if claim_nos:
            sql += f" AND claim_no IN ({','.join('?' * len(claim_nos))})"; args += list(claim_nos)
        return self._one(sql, args)["n"]

    def customers_named(self, full_name):
        return self._all("SELECT * FROM customers WHERE lower(full_name) = lower(?)", (full_name,))

    def statuses(self):
        return [r["status"] for r in self._all("SELECT DISTINCT status FROM claims")]

    def cities(self):
        return sorted({r["c"] for r in self._all("SELECT loss_city AS c FROM claims UNION SELECT city FROM garages")})
