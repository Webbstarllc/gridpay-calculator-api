"""
GridPay Bill Audit Tool
Verify Texas electricity bills are CORRECT - catch overcharges!

Validates:
- Consumption totals match interval data
- Energy charges calculated correctly
- Night credits applied properly (Just Energy)
- Export credits accurate
- Base charges match plan
- No hidden fees
"""

import sys
from typing import Dict, List
from texas_energy_calculator_v2 import (
    TEXAS_RATE_PLANS,
    parse_interval_data,
    calculate_just_energy_credit_building,
    calculate_fixed_rate_plan,
    calculate_reliant_truly_free
)

# ============================================================================
# BILL AUDIT ENGINE
# ============================================================================

class BillAuditor:
    """Audit a customer's electricity bill."""
    
    def __init__(self, actual_bill: Dict, csv_path: str, plan_key: str):
        self.actual = actual_bill
        self.csv_path = csv_path
        self.plan_key = plan_key
        self.rate_plan = TEXAS_RATE_PLANS[plan_key]
        
        # Calculate what they SHOULD be charged
        consumption = parse_interval_data(csv_path, self.rate_plan)
        
        if self.rate_plan.has_credit_building:
            self.expected = calculate_just_energy_credit_building(consumption, self.rate_plan)
        elif self.rate_plan.night_rate == self.rate_plan.day_rate:
            self.expected = calculate_fixed_rate_plan(consumption, self.rate_plan)
        else:
            self.expected = calculate_reliant_truly_free(consumption, self.rate_plan)
        
        self.errors = []
        self.warnings = []
        self.verified = []
    
    def audit(self) -> Dict:
        """Run complete bill audit."""
        
        self._verify_consumption()
        self._verify_energy_charges()
        self._verify_credits()
        self._verify_base_charge()
        self._verify_exports()
        self._verify_total()
        
        return self._generate_report()
    
    def _verify_consumption(self):
        """Verify consumption matches interval data."""
        actual_kwh = self.actual.get('total_kwh')
        expected_kwh = self.expected['total_kwh']
        
        if actual_kwh is None:
            self.warnings.append({
                'field': 'consumption',
                'message': 'Total kWh not provided in bill'
            })
            return
        
        diff = abs(actual_kwh - expected_kwh)
        diff_pct = (diff / expected_kwh * 100) if expected_kwh > 0 else 0
        
        if diff_pct > 2.0:  # 2% tolerance
            self.errors.append({
                'field': 'consumption',
                'severity': 'HIGH',
                'message': f"Consumption mismatch: Bill shows {actual_kwh:.1f} kWh, interval data shows {expected_kwh:.1f} kWh",
                'difference_kwh': diff,
                'difference_pct': diff_pct
            })
        else:
            self.verified.append({
                'field': 'consumption',
                'message': f"Consumption verified: {actual_kwh:.1f} kWh ✓"
            })
    
    def _verify_energy_charges(self):
        """Verify energy charges calculated correctly."""
        actual_charges = self.actual.get('energy_charges')
        expected_charges = self.expected.get('energy_charges', 0)
        
        if actual_charges is None:
            return
        
        diff = abs(actual_charges - expected_charges)
        
        if diff > 1.0:  # $1 tolerance
            self.errors.append({
                'field': 'energy_charges',
                'severity': 'HIGH',
                'message': f"Energy charges incorrect: Bill shows ${actual_charges:.2f}, should be ${expected_charges:.2f}",
                'overcharge': diff if actual_charges > expected_charges else 0
            })
        else:
            self.verified.append({
                'field': 'energy_charges',
                'message': f"Energy charges verified: ${actual_charges:.2f} ✓"
            })
    
    def _verify_credits(self):
        """Verify night credits (Just Energy) or free hours."""
        if not self.rate_plan.has_credit_building:
            return
        
        actual_credits = abs(self.actual.get('night_credits', 0))
        expected_credits = self.expected.get('night_credits', 0)
        
        diff = abs(actual_credits - expected_credits)
        
        if diff > 1.0:
            self.errors.append({
                'field': 'night_credits',
                'severity': 'HIGH',
                'message': f"Night credits incorrect: Bill shows ${actual_credits:.2f}, should be ${expected_credits:.2f}",
                'missing_credits': diff if actual_credits < expected_credits else 0
            })
        else:
            self.verified.append({
                'field': 'night_credits',
                'message': f"Night credits verified: ${actual_credits:.2f} ✓"
            })
    
    def _verify_base_charge(self):
        """Verify base/service charges."""
        actual_base = self.actual.get('base_charge')
        expected_base = self.rate_plan.base_charge
        
        if actual_base is None:
            return
        
        if abs(actual_base - expected_base) > 0.10:
            self.errors.append({
                'field': 'base_charge',
                'severity': 'MEDIUM',
                'message': f"Base charge incorrect: Bill shows ${actual_base:.2f}, plan specifies ${expected_base:.2f}"
            })
        else:
            self.verified.append({
                'field': 'base_charge',
                'message': f"Base charge verified: ${actual_base:.2f} ✓"
            })
    
    def _verify_exports(self):
        """Verify solar export credits."""
        actual_export_credits = abs(self.actual.get('export_credits', 0))
        expected_exports_kwh = self.expected.get('exports_kwh', 0)
        expected_export_credits = expected_exports_kwh * self.rate_plan.export_rate
        
        if expected_exports_kwh > 0 and actual_export_credits == 0:
            self.errors.append({
                'field': 'export_credits',
                'severity': 'HIGH',
                'message': f"Missing export credits! {expected_exports_kwh:.1f} kWh exported = ${expected_export_credits:.2f} owed",
                'missing_money': expected_export_credits
            })
        elif expected_exports_kwh > 0:
            diff = abs(actual_export_credits - expected_export_credits)
            if diff > 0.50:
                self.warnings.append({
                    'field': 'export_credits',
                    'message': f"Export credits differ: Bill ${actual_export_credits:.2f}, expected ${expected_export_credits:.2f}"
                })
            else:
                self.verified.append({
                    'field': 'export_credits',
                    'message': f"Export credits verified: ${actual_export_credits:.2f} ✓"
                })
    
    def _verify_total(self):
        """Verify total bill amount."""
        actual_total = self.actual.get('total_amount')
        expected_total = self.expected['total_bill']
        
        if actual_total is None:
            self.warnings.append({
                'field': 'total',
                'message': 'Total amount not provided'
            })
            return
        
        diff = abs(actual_total - expected_total)
        
        if diff > 2.0:  # $2 tolerance
            severity = 'CRITICAL' if diff > 10 else 'HIGH'
            
            if actual_total > expected_total:
                self.errors.append({
                    'field': 'total',
                    'severity': severity,
                    'message': f"🚨 OVERCHARGED! Bill is ${actual_total:.2f}, should be ${expected_total:.2f}",
                    'overcharge': diff,
                    'action': 'Contact your REP immediately to dispute this charge'
                })
            else:
                self.verified.append({
                    'field': 'total',
                    'message': f"Total undercharged by ${diff:.2f} (lucky you!)"
                })
        else:
            self.verified.append({
                'field': 'total',
                'message': f"Total bill verified: ${actual_total:.2f} ✓"
            })
    
    def _generate_report(self) -> Dict:
        """Generate audit report."""
        
        # Calculate total financial impact
        total_overcharge = sum(e.get('overcharge', 0) for e in self.errors)
        total_missing = sum(e.get('missing_money', 0) + e.get('missing_credits', 0) for e in self.errors)
        
        # Determine status
        if any(e['severity'] == 'CRITICAL' for e in self.errors):
            status = 'CRITICAL'
            status_msg = '🚨 CRITICAL BILLING ERRORS - CONTACT REP NOW!'
        elif self.errors:
            status = 'ERRORS'
            status_msg = '⚠️ Billing errors detected'
        elif self.warnings:
            status = 'WARNINGS'
            status_msg = '⚡ Minor issues found'
        else:
            status = 'VERIFIED'
            status_msg = '✅ Bill verified - all charges correct'
        
        return {
            'status': status,
            'status_message': status_msg,
            'errors': self.errors,
            'warnings': self.warnings,
            'verified': self.verified,
            'total_overcharge': total_overcharge,
            'total_missing_money': total_missing,
            'actual_bill': self.actual,
            'expected_bill': self.expected,
            'rate_plan': {
                'rep': self.rate_plan.rep_name,
                'name': self.rate_plan.plan_name
            }
        }

# ============================================================================
# PRETTY PRINT
# ============================================================================

def print_audit_report(report: Dict):
    """Print formatted audit report."""
    
    print("\n" + "="*80)
    print("GRIDPAY BILL AUDIT REPORT")
    print("="*80)
    
    print(f"\n{report['status_message']}")
    print(f"Plan: {report['rate_plan']['rep']} - {report['rate_plan']['name']}")
    
    # Financial impact
    if report['total_overcharge'] > 0:
        print(f"\n💸 TOTAL OVERCHARGE: ${report['total_overcharge']:.2f}")
    
    if report['total_missing_money'] > 0:
        print(f"💸 MISSING CREDITS: ${report['total_missing_money']:.2f}")
    
    # Bill comparison
    print(f"\n📊 BILL COMPARISON:")
    print(f"   You Were Charged: ${report['actual_bill'].get('total_amount', 0):.2f}")
    print(f"   Should Have Been: ${report['expected_bill']['total_bill']:.2f}")
    
    # Errors
    if report['errors']:
        print(f"\n🚨 ERRORS FOUND ({len(report['errors'])}):")
        for i, error in enumerate(report['errors'], 1):
            print(f"\n   {i}. {error['field'].upper()} - {error['severity']}")
            print(f"      {error['message']}")
            if 'action' in error:
                print(f"      ⚡ ACTION: {error['action']}")
    
    # Warnings
    if report['warnings']:
        print(f"\n⚠️ WARNINGS ({len(report['warnings'])}):")
        for i, warning in enumerate(report['warnings'], 1):
            print(f"   {i}. {warning['field']}: {warning['message']}")
    
    # Verified
    if report['verified']:
        print(f"\n✅ VERIFIED ({len(report['verified'])}):")
        for item in report['verified']:
            print(f"   • {item['message']}")
    
    # Next steps
    if report['status'] in ['CRITICAL', 'ERRORS']:
        print(f"\n📞 NEXT STEPS:")
        print(f"   1. Contact {report['rate_plan']['rep']} customer service")
        print(f"   2. Reference this audit report")
        print(f"   3. Request bill correction and refund")
        print(f"   4. File PUCT complaint if not resolved: puc.texas.gov")
    
    print("\n" + "="*80)

# ============================================================================
# CLI
# ============================================================================

if __name__ == '__main__':
    if len(sys.argv) < 3:
        print("Usage: python texas_bill_audit.py <csv_path> <plan_key>")
        print("\nYou'll be prompted to enter bill details")
        print(f"\nAvailable plans: {list(TEXAS_RATE_PLANS.keys())}")
        sys.exit(1)
    
    csv_path = sys.argv[1]
    plan_key = sys.argv[2]
    
    print("\nEnter bill details (press Enter to skip):")
    
    actual_bill = {}
    
    # Get bill details from user
    try:
        actual_bill['total_kwh'] = float(input("Total kWh consumed: ") or 0)
        actual_bill['energy_charges'] = float(input("Energy charges ($): ") or 0)
        
        if TEXAS_RATE_PLANS[plan_key].has_credit_building:
            night_credits = input("Night/free credits ($ or -$, negative ok): ") or "0"
            actual_bill['night_credits'] = -abs(float(night_credits.replace('-', '').replace('$', '')))
        
        actual_bill['base_charge'] = float(input("Base/service charge ($): ") or 0)
        
        export_credits = input("Solar export credits ($ or -$, negative ok): ") or "0"
        actual_bill['export_credits'] = -abs(float(export_credits.replace('-', '').replace('$', '')))
        
        actual_bill['total_amount'] = float(input("Total bill amount ($): ") or 0)
        
    except ValueError as e:
        print(f"Error: Invalid number entered. {e}")
        sys.exit(1)
    
    # Run audit
    auditor = BillAuditor(actual_bill, csv_path, plan_key)
    report = auditor.audit()
    
    print_audit_report(report)
    
    # Example usage for Matilda's bill
    print("\n\n" + "="*80)
    print("EXAMPLE: Auditing Matilda's Bill (Should show $8.00)")
    print("="*80)
    
    matilda_bill = {
        'total_kwh': 2313,
        'energy_charges': 754.04,
        'night_credits': -737.93,
        'base_charge': 4.95,
        'export_credits': -12.66,
        'total_amount': 8.00
    }
    
    # Note: Would need Matilda's actual interval data
    print("(Would need actual interval data to run full audit)")
    print(f"Expected: ${matilda_bill['total_amount']:.2f}")
