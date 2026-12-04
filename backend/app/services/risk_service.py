from app.core.config import settings
from app.schemas.prediction import RiskAssessment, DecisionAction

class RiskService:
    def evaluate_risk(self, raw_prob: float, calibrated_prob: float) -> tuple[RiskAssessment, DecisionAction]:
        """
        Maps calibrated probability to Risk Assessment (0-100 score, risk level)
        and Decision Action (APPROVE, REVIEW, BLOCK) following the policy in Notebooks 4 & 5.
        """
        risk_score = round(calibrated_prob * 100.0, 2)

        if calibrated_prob < settings.TAU_REVIEW:
            risk_level = "LOW"
            action = "APPROVE"
            decision = "LEGITIMATE"
            rule = f"Calibrated probability < {settings.TAU_REVIEW:.2f} (Auto-Approval)"
        elif calibrated_prob < settings.TAU_BLOCK:
            risk_level = "HIGH" if calibrated_prob >= 0.50 else "MEDIUM"
            action = "REVIEW"
            decision = "SUSPICIOUS"
            rule = f"{settings.TAU_REVIEW:.2f} <= Calibrated probability < {settings.TAU_BLOCK:.2f} (Triage to Analyst Queue)"
        else:
            risk_level = "CRITICAL"
            action = "BLOCK"
            decision = "FRAUD"
            rule = f"Calibrated probability >= {settings.TAU_BLOCK:.2f} (Automated Decline)"

        risk = RiskAssessment(
            raw_probability=round(raw_prob, 4),
            calibrated_probability=round(calibrated_prob, 4),
            risk_score=risk_score,
            risk_level=risk_level
        )

        decision_obj = DecisionAction(
            decision=decision,
            action=action,
            policy_rule=rule
        )

        return risk, decision_obj

risk_service = RiskService()
