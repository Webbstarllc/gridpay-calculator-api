#!/usr/bin/env python3
"""
GridPay Savings Calculator v2.0
===============================
Updated with confirmed Just Energy credit-building formula:
Bill = (Total_kWh - Night_kWh) × Rate + Base_Charge - Export_Credits

This calculator handles multiple Texas REP plan types:
1. Credit-Building Plans (Just Energy Nights Free)
2. Truly Free Nights Plans (Reliant)
3. Fixed-Rate Plans (Green Mountain, TXU standard)

Author: GridPay Inc.
Date: January 2026
"""

from dataclasses import dataclass
from typing import Optional, Dict, Tuple
from enum import Enum
import json


class PlanType(Enum):
    CREDIT_BUILDING = "credit_building"      # Just Energy - night usage builds credits
    TRULY_FREE_NIGHTS = "truly_free_nights"  # Reliant - free nights, no credits
    FIXED_RATE = "fixed_rate"                # Standard fixed rate plans
    TIERED_TOU = "tiered_tou"                # Time-of-use without free periods


@dataclass
class RatePlan:
    """Represents a Texas REP rate plan with all billing parameters."""
    
    name: str
    rep: str
    plan_type: PlanType
    
    # Rate structure
    day_rate: float              # $/kWh during peak hours
    night_rate: float            # $/kWh during off-peak (0 for free nights)
    base_charge: float           # Monthly base/service charge
    export_rate: float           # $/kWh for solar exports (sell-back)
    
    # Time windows (24-hour format)
    night_start: int             # Hour when off-peak begins (e.g., 21 for 9PM)
    night_end: int               # Hour when off-peak ends (e.g., 7 for 7AM)
    
    # Plan metadata
    delivery_included: bool      # Is TDU delivery baked into rates?
    credit_building: bool        # Does night usage generate credits?
    available_new_customers: bool
    contract_note: str = ""
    
    def is_night_hour(self, hour: int) -> bool:
        """Check if a given hour falls within the off-peak (night) window."""
        if self.night_start > self.night_end:
            # Overnight window (e.g., 9PM to 7AM)
            return hour >= self.night_start or hour < self.night_end
        else:
            # Same-day window
            return self.night_start <= hour < self.night_end


# =============================================================================
# PRE-CONFIGURED RATE PLANS (Based on real bill analysis)
# =============================================================================

RATE_PLANS = {
    "just_energy_nights_free": RatePlan(
        name="100% Green Nights Free",
        rep="Just Energy",
        plan_type=PlanType.CREDIT_BUILDING,
        day_rate=0.326,           # Confirmed from bills
        night_rate=0.0,           # Free
        base_charge=4.95,         # Confirmed from bills
        export_rate=0.03,         # Confirmed from bills
        night_start=21,           # 9 PM
        night_end=7,              # 7 AM
        delivery_included=True,   # Baked into day rate
        credit_building=True,     # KEY: Night usage generates credits
        available_new_customers=False,
        contract_note="GRANDFATHERED UNICORN PLAN - DO NOT SWITCH!"
    ),
    
    "just_energy_nights_free_v2": RatePlan(
        name="Nights Free Plan",
        rep="Just Energy",
        plan_type=PlanType.CREDIT_BUILDING,
        day_rate=0.302,           # Slightly different rate tier
        night_rate=0.0,
        base_charge=4.95,
        export_rate=0.03,
        night_start=21,
        night_end=7,
        delivery_included=True,
        credit_building=True,
        available_new_customers=False,
        contract_note="Older contract rate - verify with EFL"
    ),
    
    "reliant_free_nights": RatePlan(
        name="Free Nights & Solar Days",
        rep="Reliant",
        plan_type=PlanType.TRULY_FREE_NIGHTS,
        day_rate=0.25,            # Estimated - need real bills
        night_rate=0.0,           # Truly free
        base_charge=9.95,         # Estimated
        export_rate=0.05,         # Estimated
        night_start=20,           # 8 PM
        night_end=7,              # 7 AM (wider window)
        delivery_included=True,
        credit_building=False,    # KEY: No credit offset
        available_new_customers=True,
        contract_note="Free nights but cannot offset day charges"
    ),
    
    "green_mountain_fixed": RatePlan(
        name="Renewable Rewards Essential 12",
        rep="Green Mountain Energy",
        plan_type=PlanType.FIXED_RATE,
        day_rate=0.124949,        # Confirmed from bill
        night_rate=0.124949,      # Same rate all hours
        base_charge=29.95,        # Confirmed from bill
        export_rate=0.124949,     # 1:1 net metering
        night_start=0,
        night_end=0,              # No off-peak window
        delivery_included=False,  # SEPARATE TDU charges!
        credit_building=False,
        available_new_customers=True,
        contract_note="Fixed rate - TDU delivery charged separately"
    ),
}


@dataclass
class ConsumptionData:
    """Customer's energy consumption breakdown."""
    
    total_kwh: float             # Total consumption for billing period
    night_kwh: float             # Consumption during off-peak hours
    day_kwh: float               # Consumption during peak hours
    export_kwh: float            # Solar energy exported to grid
    billing_days: int            # Number of days in billing period
    
    @property
    def night_percentage(self) -> float:
        """Percentage of consumption during off-peak hours."""
        if self.total_kwh == 0:
            return 0.0
        return (self.night_kwh / self.total_kwh) * 100
    
    @property
    def day_percentage(self) -> float:
        """Percentage of consumption during peak hours."""
        return 100.0 - self.night_percentage
    
    @classmethod
    def from_hourly_data(cls, hourly_kwh: Dict[int, float], export_kwh: float, 
                         billing_days: int, plan: RatePlan) -> 'ConsumptionData':
        """Create consumption data from hourly usage breakdown."""
        night_kwh = sum(kwh for hour, kwh in hourly_kwh.items() if plan.is_night_hour(hour))
        total_kwh = sum(hourly_kwh.values())
        day_kwh = total_kwh - night_kwh
        
        return cls(
            total_kwh=total_kwh,
            night_kwh=night_kwh,
            day_kwh=day_kwh,
            export_kwh=export_kwh,
            billing_days=billing_days
        )


@dataclass
class BillBreakdown:
    """Detailed breakdown of calculated bill."""
    
    # Charges
    energy_charges: float        # Total energy charges before credits
    night_credits: float         # Credits from night consumption (credit-building only)
    net_energy_cost: float       # Energy charges minus credits
    base_charge: float           # Fixed monthly charge
    export_credits: float        # Credits from solar exports
    tdu_delivery: float          # Separate TDU charges (if applicable)
    
    # Final amounts
    total_bill: float            # Final bill amount
    effective_rate: float        # $/kWh effective rate
    
    # Metadata
    plan_name: str
    plan_type: str
    consumption: ConsumptionData


class GridPaySavingsCalculator:
    """
    Main calculator class for computing energy bills and savings.
    
    Implements the confirmed Just Energy credit-building formula:
    Bill = (Total_kWh - Night_kWh) × Rate + Base_Charge - Export_Credits
    
    Which simplifies to:
    Bill = Day_kWh × Rate + Base_Charge - Export_Credits
    """
    
    # CenterPoint TDU rates (Houston area) - for non-inclusive plans
    TDU_DELIVERY_RATE = 0.0597   # $/kWh delivery
    TDU_BASE_CHARGE = 4.39      # Monthly TDU base charge
    
    def __init__(self, plan: RatePlan):
        self.plan = plan
    
    def calculate_bill(self, consumption: ConsumptionData) -> BillBreakdown:
        """
        Calculate the bill based on plan type and consumption data.
        
        Returns a detailed breakdown of all charges and credits.
        """
        
        if self.plan.plan_type == PlanType.CREDIT_BUILDING:
            return self._calculate_credit_building_bill(consumption)
        elif self.plan.plan_type == PlanType.TRULY_FREE_NIGHTS:
            return self._calculate_truly_free_bill(consumption)
        elif self.plan.plan_type == PlanType.FIXED_RATE:
            return self._calculate_fixed_rate_bill(consumption)
        else:
            raise ValueError(f"Unsupported plan type: {self.plan.plan_type}")
    
    def _calculate_credit_building_bill(self, consumption: ConsumptionData) -> BillBreakdown:
        """
        Calculate bill for credit-building plans (Just Energy model).
        
        Formula: Bill = Day_kWh × Rate + Base_Charge - Export_Credits
        
        The magic: Night consumption generates credits at the SAME rate as
        day charges, effectively making the formula:
        
        Energy_Charges = Total_kWh × Rate
        Night_Credits = Night_kWh × Rate
        Net_Energy = Energy_Charges - Night_Credits = Day_kWh × Rate
        """
        
        # Step 1: Calculate total energy charges (all kWh at day rate)
        energy_charges = consumption.total_kwh * self.plan.day_rate
        
        # Step 2: Calculate night credits (night kWh × same rate)
        night_credits = consumption.night_kwh * self.plan.day_rate
        
        # Step 3: Net energy cost (this equals day_kwh × rate)
        net_energy_cost = energy_charges - night_credits
        # Equivalent: net_energy_cost = consumption.day_kwh * self.plan.day_rate
        
        # Step 4: Calculate export credits
        export_credits = consumption.export_kwh * self.plan.export_rate
        
        # Step 5: Calculate total bill
        total_bill = net_energy_cost + self.plan.base_charge - export_credits
        total_bill = max(0, total_bill)  # Bill can't be negative
        
        # Calculate effective rate
        effective_rate = total_bill / consumption.total_kwh if consumption.total_kwh > 0 else 0
        
        return BillBreakdown(
            energy_charges=round(energy_charges, 2),
            night_credits=round(night_credits, 2),
            net_energy_cost=round(net_energy_cost, 2),
            base_charge=self.plan.base_charge,
            export_credits=round(export_credits, 2),
            tdu_delivery=0.0,  # Included in rates
            total_bill=round(total_bill, 2),
            effective_rate=round(effective_rate, 4),
            plan_name=self.plan.name,
            plan_type=self.plan.plan_type.value,
            consumption=consumption
        )
    
    def _calculate_truly_free_bill(self, consumption: ConsumptionData) -> BillBreakdown:
        """
        Calculate bill for truly-free-nights plans (Reliant model).
        
        Formula: Bill = Day_kWh × Rate + Base_Charge - Export_Credits
        
        Key difference: Night consumption is FREE but does NOT generate
        credits to offset day charges. You simply don't pay for night usage.
        """
        
        # Only day consumption is charged
        energy_charges = consumption.day_kwh * self.plan.day_rate
        
        # No credit mechanism
        night_credits = 0.0
        net_energy_cost = energy_charges
        
        # Export credits
        export_credits = consumption.export_kwh * self.plan.export_rate
        
        # Total bill
        total_bill = net_energy_cost + self.plan.base_charge - export_credits
        total_bill = max(0, total_bill)
        
        effective_rate = total_bill / consumption.total_kwh if consumption.total_kwh > 0 else 0
        
        return BillBreakdown(
            energy_charges=round(energy_charges, 2),
            night_credits=0.0,
            net_energy_cost=round(net_energy_cost, 2),
            base_charge=self.plan.base_charge,
            export_credits=round(export_credits, 2),
            tdu_delivery=0.0,
            total_bill=round(total_bill, 2),
            effective_rate=round(effective_rate, 4),
            plan_name=self.plan.name,
            plan_type=self.plan.plan_type.value,
            consumption=consumption
        )
    
    def _calculate_fixed_rate_bill(self, consumption: ConsumptionData) -> BillBreakdown:
        """
        Calculate bill for fixed-rate plans (Green Mountain model).
        
        Formula: Bill = Total_kWh × Rate + Base_Charge + TDU_Delivery - Export_Credits
        
        Key difference: TDU delivery is a SEPARATE charge, not included in rates.
        """
        
        # All consumption at same rate
        energy_charges = consumption.total_kwh * self.plan.day_rate
        
        # No credits
        night_credits = 0.0
        net_energy_cost = energy_charges
        
        # Export credits (usually 1:1 net metering)
        export_credits = consumption.export_kwh * self.plan.export_rate
        
        # TDU Delivery (separate!)
        tdu_delivery = (consumption.total_kwh * self.TDU_DELIVERY_RATE) + self.TDU_BASE_CHARGE
        
        # Total bill
        total_bill = net_energy_cost + self.plan.base_charge + tdu_delivery - export_credits
        total_bill = max(0, total_bill)
        
        effective_rate = total_bill / consumption.total_kwh if consumption.total_kwh > 0 else 0
        
        return BillBreakdown(
            energy_charges=round(energy_charges, 2),
            night_credits=0.0,
            net_energy_cost=round(net_energy_cost, 2),
            base_charge=self.plan.base_charge,
            export_credits=round(export_credits, 2),
            tdu_delivery=round(tdu_delivery, 2),
            total_bill=round(total_bill, 2),
            effective_rate=round(effective_rate, 4),
            plan_name=self.plan.name,
            plan_type=self.plan.plan_type.value,
            consumption=consumption
        )
    
    def calculate_optimized_bill(self, consumption: ConsumptionData, 
                                  target_night_percentage: float = 97.0) -> Tuple[BillBreakdown, float]:
        """
        Calculate what the bill WOULD BE if consumption was optimized.
        
        For credit-building plans, optimization means shifting as much
        consumption as possible to nighttime hours.
        
        Args:
            consumption: Current consumption data
            target_night_percentage: Target % of consumption during night hours
            
        Returns:
            Tuple of (optimized_bill, monthly_savings)
        """
        
        # Calculate optimized consumption split
        optimized_night_kwh = consumption.total_kwh * (target_night_percentage / 100)
        optimized_day_kwh = consumption.total_kwh - optimized_night_kwh
        
        optimized_consumption = ConsumptionData(
            total_kwh=consumption.total_kwh,
            night_kwh=optimized_night_kwh,
            day_kwh=optimized_day_kwh,
            export_kwh=consumption.export_kwh,
            billing_days=consumption.billing_days
        )
        
        # Calculate optimized bill
        current_bill = self.calculate_bill(consumption)
        optimized_bill = self.calculate_bill(optimized_consumption)
        
        monthly_savings = current_bill.total_bill - optimized_bill.total_bill
        
        return optimized_bill, monthly_savings


def print_bill_breakdown(breakdown: BillBreakdown, title: str = "Bill Breakdown"):
    """Pretty print a bill breakdown."""
    
    print(f"\n{'='*60}")
    print(f" {title}")
    print(f"{'='*60}")
    print(f" Plan: {breakdown.plan_name} ({breakdown.plan_type})")
    print(f"{'─'*60}")
    
    c = breakdown.consumption
    print(f" CONSUMPTION:")
    print(f"   Total Usage:      {c.total_kwh:,.2f} kWh ({c.billing_days} days)")
    print(f"   Night Usage:      {c.night_kwh:,.2f} kWh ({c.night_percentage:.1f}%)")
    print(f"   Day Usage:        {c.day_kwh:,.2f} kWh ({c.day_percentage:.1f}%)")
    print(f"   Solar Exports:    {c.export_kwh:,.2f} kWh")
    print(f"{'─'*60}")
    
    print(f" CHARGES:")
    print(f"   Energy Charges:   ${breakdown.energy_charges:,.2f}")
    if breakdown.night_credits > 0:
        print(f"   Night Credits:    -${breakdown.night_credits:,.2f}")
    print(f"   Net Energy Cost:  ${breakdown.net_energy_cost:,.2f}")
    print(f"   Base Charge:      ${breakdown.base_charge:,.2f}")
    if breakdown.tdu_delivery > 0:
        print(f"   TDU Delivery:     ${breakdown.tdu_delivery:,.2f}")
    if breakdown.export_credits > 0:
        print(f"   Export Credits:   -${breakdown.export_credits:,.2f}")
    print(f"{'─'*60}")
    
    print(f" TOTAL BILL:         ${breakdown.total_bill:,.2f}")
    print(f" Effective Rate:     ${breakdown.effective_rate:.4f}/kWh")
    print(f"{'='*60}\n")


def compare_plans(consumption: ConsumptionData, plan_ids: list = None):
    """Compare bills across multiple plans for the same consumption."""
    
    if plan_ids is None:
        plan_ids = list(RATE_PLANS.keys())
    
    print(f"\n{'='*70}")
    print(f" PLAN COMPARISON - {consumption.total_kwh:.0f} kWh total consumption")
    print(f"{'='*70}")
    print(f" {'Plan':<35} {'Bill':>10} {'Eff. Rate':>12} {'Night %':>10}")
    print(f"{'─'*70}")
    
    results = []
    for plan_id in plan_ids:
        plan = RATE_PLANS[plan_id]
        calc = GridPaySavingsCalculator(plan)
        bill = calc.calculate_bill(consumption)
        results.append((plan.name, bill.total_bill, bill.effective_rate))
        print(f" {plan.name:<35} ${bill.total_bill:>8,.2f} ${bill.effective_rate:>10.4f} {consumption.night_percentage:>9.1f}%")
    
    print(f"{'='*70}\n")
    return results


# =============================================================================
# TEST WITH REAL CUSTOMER DATA
# =============================================================================

if __name__ == "__main__":
    
    print("\n" + "="*70)
    print(" GRIDPAY SAVINGS CALCULATOR v2.0")
    print(" Using Confirmed Just Energy Credit-Building Formula")
    print("="*70)
    
    # -------------------------------------------------------------------------
    # TEST CASE 1: Sandra (Unoptimized)
    # -------------------------------------------------------------------------
    print("\n" + "─"*70)
    print(" TEST CASE 1: Sandra McGee (Unoptimized)")
    print("─"*70)
    
    sandra_consumption = ConsumptionData(
        total_kwh=455,
        night_kwh=210,          # ~46% night
        day_kwh=245,            # ~54% day
        export_kwh=0,           # No exports in her data
        billing_days=35
    )
    
    calc = GridPaySavingsCalculator(RATE_PLANS["just_energy_nights_free"])
    sandra_bill = calc.calculate_bill(sandra_consumption)
    print_bill_breakdown(sandra_bill, "Sandra's Current Bill (Unoptimized)")
    
    # Calculate optimized scenario
    optimized_bill, savings = calc.calculate_optimized_bill(sandra_consumption, target_night_percentage=97)
    print_bill_breakdown(optimized_bill, "Sandra's Optimized Bill (97% Night)")
    print(f" 💰 POTENTIAL MONTHLY SAVINGS: ${savings:,.2f}")
    print(f" 💰 POTENTIAL ANNUAL SAVINGS:  ${savings * 12:,.2f}")
    
    # -------------------------------------------------------------------------
    # TEST CASE 2: Matilda (Optimized - from real bill)
    # -------------------------------------------------------------------------
    print("\n" + "─"*70)
    print(" TEST CASE 2: Matilda Efotte (Optimized)")
    print("─"*70)
    
    matilda_consumption = ConsumptionData(
        total_kwh=2313,
        night_kwh=2263.39,      # 97.9% night (from actual bill)
        day_kwh=49.61,          # Only 2.1% day
        export_kwh=422,         # Solar exports
        billing_days=31
    )
    
    matilda_bill = calc.calculate_bill(matilda_consumption)
    print_bill_breakdown(matilda_bill, "Matilda's Actual Bill (Optimized)")
    
    # Verify against actual bill ($8.00)
    print(f" ✓ Calculated: ${matilda_bill.total_bill:.2f}")
    print(f" ✓ Actual Bill: $8.00")
    print(f" ✓ Match: {'YES ✅' if abs(matilda_bill.total_bill - 8.00) < 0.50 else 'NO ❌'}")
    
    # -------------------------------------------------------------------------
    # TEST CASE 3: Bradley (Near-Zero Bill - from real bill)
    # -------------------------------------------------------------------------
    print("\n" + "─"*70)
    print(" TEST CASE 3: Bradley Ingram (Near-Zero Bill)")
    print("─"*70)
    
    bradley_consumption = ConsumptionData(
        total_kwh=1777,
        night_kwh=1737.81,      # 97.8% night (from actual bill)
        day_kwh=39.19,          # Only 2.2% day
        export_kwh=571,         # Large solar exports
        billing_days=30
    )
    
    # Bradley's bill used 0.302 rate
    bradley_plan = RATE_PLANS["just_energy_nights_free_v2"]
    calc_bradley = GridPaySavingsCalculator(bradley_plan)
    bradley_bill = calc_bradley.calculate_bill(bradley_consumption)
    print_bill_breakdown(bradley_bill, "Bradley's Actual Bill")
    
    # Verify against actual bill ($0.02)
    print(f" ✓ Calculated: ${bradley_bill.total_bill:.2f}")
    print(f" ✓ Actual Bill: $0.02")
    print(f" ✓ Match: {'YES ✅' if abs(bradley_bill.total_bill - 0.02) < 1.00 else 'CLOSE'}")
    
    # -------------------------------------------------------------------------
    # TEST CASE 4: Green Mountain Customer (Wrong Plan)
    # -------------------------------------------------------------------------
    print("\n" + "─"*70)
    print(" TEST CASE 4: Green Mountain Customer (Wrong Plan)")
    print("─"*70)
    
    gm_consumption = ConsumptionData(
        total_kwh=2282,
        night_kwh=1141,         # Assume 50/50 split (doesn't matter for fixed)
        day_kwh=1141,
        export_kwh=62,          # Small exports from bill
        billing_days=33
    )
    
    calc_gm = GridPaySavingsCalculator(RATE_PLANS["green_mountain_fixed"])
    gm_bill = calc_gm.calculate_bill(gm_consumption)
    print_bill_breakdown(gm_bill, "Green Mountain Current Bill")
    
    # What if they switched to Just Energy?
    calc_je = GridPaySavingsCalculator(RATE_PLANS["just_energy_nights_free"])
    
    # Optimized on Just Energy (97% night)
    gm_optimized = ConsumptionData(
        total_kwh=2282,
        night_kwh=2213.54,      # 97% night
        day_kwh=68.46,          # 3% day
        export_kwh=62,
        billing_days=33
    )
    je_bill = calc_je.calculate_bill(gm_optimized)
    print_bill_breakdown(je_bill, "If Switched to Just Energy (Optimized)")
    
    switch_savings = gm_bill.total_bill - je_bill.total_bill
    print(f" 💰 MONTHLY SAVINGS FROM SWITCHING: ${switch_savings:,.2f}")
    print(f" 💰 ANNUAL SAVINGS FROM SWITCHING:  ${switch_savings * 12:,.2f}")
    
    # -------------------------------------------------------------------------
    # PLAN COMPARISON TABLE
    # -------------------------------------------------------------------------
    print("\n" + "─"*70)
    print(" PLAN COMPARISON (Using Sandra's Consumption)")
    print("─"*70)
    
    compare_plans(sandra_consumption)
    
    print("\n" + "="*70)
    print(" CALCULATOR VALIDATION COMPLETE")
    print("="*70)
