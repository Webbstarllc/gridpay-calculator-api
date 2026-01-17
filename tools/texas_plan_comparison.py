"""
GridPay Plan Comparison Tool
Compare ALL Texas electricity plans to find the best one

Answers the question: "Which plan should I be on?"
"""

import sys
from typing import Dict, List
from texas_energy_calculator_v2 import (
    TEXAS_RATE_PLANS,
    calculate_gridpay_savings,
    Battery
)

# ============================================================================
# PLAN COMPARISON ENGINE
# ============================================================================

def compare_all_plans(csv_path: str, current_plan_key: str = None, 
                     battery_capacity: float = 13.5) -> Dict:
    """
    Compare customer's consumption against ALL available plans.
    
    Returns ranked list from best to worst with savings projections.
    """
    results = []
    
    for plan_key in TEXAS_RATE_PLANS.keys():
        try:
            analysis = calculate_gridpay_savings(csv_path, plan_key, battery_capacity)
            
            results.append({
                'plan_key': plan_key,
                'rep': analysis['rate_plan']['rep'],
                'plan_name': analysis['rate_plan']['name'],
                'plan_type': analysis['rate_plan']['type'],
                'notes': analysis['rate_plan']['notes'],
                'is_current': (plan_key == current_plan_key),
                'current_monthly_bill': analysis['current_state']['monthly_bill'],
                'optimized_monthly_bill': analysis['optimized_state']['monthly_bill'],
                'monthly_savings': analysis['savings']['monthly'],
                'annual_savings': analysis['savings']['annual'],
                'percent_reduction': analysis['savings']['percent_reduction'],
                'night_pct_current': (analysis['current_state']['night_kwh'] / 
                                     (analysis['current_state']['night_kwh'] + analysis['current_state']['day_kwh']) * 100)
                                    if (analysis['current_state']['night_kwh'] + analysis['current_state']['day_kwh']) > 0 else 0,
                'night_pct_optimized': (analysis['optimized_state']['night_kwh'] / 
                                       (analysis['optimized_state']['night_kwh'] + analysis['optimized_state']['day_kwh']) * 100)
                                      if (analysis['optimized_state']['night_kwh'] + analysis['optimized_state']['day_kwh']) > 0 else 0,
            })
        except Exception as e:
            print(f"Warning: Could not analyze {plan_key}: {str(e)}")
    
    # Sort by optimized monthly bill (lowest = best)
    results.sort(key=lambda x: x['optimized_monthly_bill'])
    
    # Add rank
    for i, result in enumerate(results, 1):
        result['rank'] = i
    
    return {
        'plans': results,
        'recommendation': _generate_recommendation(results, current_plan_key)
    }

def _generate_recommendation(plans: List[Dict], current_plan_key: str) -> Dict:
    """Generate smart switching recommendation."""
    
    best_plan = plans[0]
    current_plan = next((p for p in plans if p['is_current']), None)
    
    # Check if on unicorn plan
    is_on_unicorn = current_plan and 'unicorn' in current_plan['notes'].lower()
    
    if is_on_unicorn:
        return {
            'action': 'KEEP',
            'urgency': 'CRITICAL',
            'message': f"🦄 DO NOT SWITCH! You're on a grandfathered plan that's no longer available. If you switch, you can NEVER get back on it. Optimize what you have!",
            'best_plan': current_plan
        }
    
    if not current_plan:
        return {
            'action': 'SWITCH',
            'urgency': 'MEDIUM',
            'message': f"Based on your usage, {best_plan['rep']} {best_plan['plan_name']} is your best option. You'll pay ${best_plan['optimized_monthly_bill']:.2f}/month after optimization.",
            'best_plan': best_plan
        }
    
    if current_plan['rank'] == 1:
        return {
            'action': 'KEEP',
            'urgency': 'LOW',
            'message': f"✅ You're already on the best plan! Just need to optimize your battery settings.",
            'best_plan': current_plan
        }
    
    # Should switch
    switch_savings = current_plan['optimized_monthly_bill'] - best_plan['optimized_monthly_bill']
    
    if switch_savings > 30:
        urgency = 'HIGH'
        message = f"🚨 You're overpaying by ${switch_savings:.2f}/month! Switch to {best_plan['rep']} and save ${switch_savings * 12:.2f}/year."
    elif switch_savings > 10:
        urgency = 'MEDIUM'
        message = f"💡 You could save ${switch_savings:.2f}/month by switching to {best_plan['rep']}. That's ${switch_savings * 12:.2f}/year."
    else:
        urgency = 'LOW'
        message = f"Minor savings available (${switch_savings:.2f}/month) by switching to {best_plan['rep']}. May not be worth the hassle."
    
    return {
        'action': 'CONSIDER_SWITCH',
        'urgency': urgency,
        'message': message,
        'best_plan': best_plan,
        'current_plan': current_plan,
        'switch_savings_monthly': switch_savings,
        'switch_savings_annual': switch_savings * 12
    }

# ============================================================================
# PRETTY PRINT
# ============================================================================

def print_comparison(result: Dict):
    """Print formatted comparison report."""
    
    print("\n" + "="*80)
    print("GRIDPAY PLAN COMPARISON REPORT")
    print("="*80)
    
    # Recommendation
    rec = result['recommendation']
    print(f"\n🎯 RECOMMENDATION: {rec['action']}")
    print(f"   Urgency: {rec['urgency']}")
    print(f"   {rec['message']}")
    
    # Top 3 plans
    print(f"\n{'='*80}")
    print("TOP 3 PLANS FOR YOUR USAGE PATTERN:")
    print(f"{'='*80}")
    print(f"{'Rank':<6} {'Plan':<40} {'Current':<12} {'Optimized':<12} {'Savings':<10}")
    print("-"*80)
    
    for plan in result['plans'][:3]:
        rank_emoji = "🥇" if plan['rank'] == 1 else "🥈" if plan['rank'] == 2 else "🥉"
        current_emoji = " ✅" if plan['is_current'] else ""
        
        plan_name = f"{plan['rep']} - {plan['plan_name']}"
        if len(plan_name) > 38:
            plan_name = plan_name[:35] + "..."
        
        print(f"{rank_emoji}{plan['rank']:<5} {plan_name:<40} "
              f"${plan['current_monthly_bill']:>10.2f} ${plan['optimized_monthly_bill']:>10.2f} "
              f"${plan['monthly_savings']:>8.2f}{current_emoji}")
    
    # Detailed breakdown
    print(f"\n{'='*80}")
    print("DETAILED ANALYSIS:")
    print(f"{'='*80}")
    
    for plan in result['plans'][:3]:
        print(f"\n#{plan['rank']} - {plan['rep']} {plan['plan_name']}")
        print(f"    Type: {plan['plan_type']}")
        print(f"    Current Bill: ${plan['current_monthly_bill']:.2f}/month")
        print(f"    Optimized Bill: ${plan['optimized_monthly_bill']:.2f}/month")
        print(f"    Savings: ${plan['monthly_savings']:.2f}/month (${plan['annual_savings']:.2f}/year)")
        print(f"    Night Usage: {plan['night_pct_current']:.0f}% → {plan['night_pct_optimized']:.0f}% (optimized)")
        
        if plan['notes']:
            print(f"    💡 {plan['notes']}")
    
    print("\n" + "="*80)

# ============================================================================
# CLI
# ============================================================================

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python texas_plan_comparison.py <csv_path> [current_plan_key]")
        print(f"\nAvailable plans: {list(TEXAS_RATE_PLANS.keys())}")
        sys.exit(1)
    
    csv_path = sys.argv[1]
    current_plan = sys.argv[2] if len(sys.argv) > 2 else None
    
    result = compare_all_plans(csv_path, current_plan)
    print_comparison(result)
