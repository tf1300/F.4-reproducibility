CROP_COST = 0.15  # Audio quality/utility loss from aggressive cropping
PLATFORM_PENALTY = 0.20  # Risk of automated content rejection

def payoff_with_evasion(p_detect, penalty_F, comply_cost, crop_cost=CROP_COST):
    """Include evasion costs in payoff calculation"""
    cheat_payoff = 1.0 - (p_detect * penalty_F) - crop_cost
    comply_payoff = 1.0 - comply_cost
    return comply_payoff > cheat_payoff
