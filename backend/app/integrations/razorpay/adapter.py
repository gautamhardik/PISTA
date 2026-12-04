from typing import Dict, Any, Optional
from app.schemas.transaction import TransactionInput
from app.core.logging import logger

class RazorpayTransactionAdapter:
    """
    Translates raw Razorpay order, payment, and customer payloads into
    canonical RiskGuard TransactionInput suitable for the 492-feature ML model.

    SCIENTIFIC METHODOLOGY, COVARIATE SHIFT & ARCHITECTURAL MAPPING DOCUMENTATION:
    -----------------------------------------------------------------------------------------------------
    IMPORTANT SCIENTIFIC CAVEAT:
    The Razorpay integration is a technical integration demonstration using the IEEE-CIS-trained
    RiskGuard champion model. Because Razorpay transaction data does not contain the complete IEEE-CIS
    feature space, unavailable features remain missing according to the established preprocessing protocol.
    Therefore, RiskGuard's Razorpay-mode predictions should be interpreted as model outputs under
    distribution shift, not as independently validated Razorpay fraud-performance metrics.
    -----------------------------------------------------------------------------------------------------
    Razorpay Source Field     RiskGuard Canonical Field   IEEE-CIS ML Feature   Transformation & Rationale
    -----------------------------------------------------------------------------------------------------
    payment.amount (paise)    amount_inr -> amount_usd    TransactionAmt        UNIT COMPATIBILITY TRANSFORMATION:
                                                                                Scaled from INR paise to INR float, then
                                                                                converted using fixed 1/83.0 rate so the
                                                                                monetary feature uses the same nominal unit
                                                                                (USD) as training data. Does not claim statistical
                                                                                equivalence to IEEE-CIS dollar distribution.
    payment.method            product_cd                  ProductCD             PROVIDER PROXY MAPPING:
                                                                                "card" -> "C" (Card), other methods -> "W" (Web).
                                                                                Populated as a provider-to-dataset proxy mapping;
                                                                                not semantically identical to IEEE-CIS categories.
    payment.card.network      card_network                card4                 Lowercase network string ("visa", "mastercard", etc.).
    payment.card.type         card_type                   card6                 Card classification ("credit" or "debit").
    payment.card.last4        synthetic_card_id           card1                 DERIVED INTEGRATION IDENTIFIER:
                                                                                Numerical proxy derived from last4 digits (last4 * 10).
                                                                                Explicitly classified as an integration proxy, not
                                                                                real device or fraud intelligence.
    payment.email             email_domain                P_emaildomain         Domain extracted after "@" symbol ("gmail.com", etc.).
    customer.device_type      device_type                 DeviceType            Client device category ("desktop" or "mobile").
    payment.user_agent        device_info                 DeviceInfo            Raw browser user agent string.
    customer.addr1            billing_region              addr1                 Billing state / regional proxy code.
    customer.addr2            country_code                addr2                 Country / international billing proxy.
    -----------------------------------------------------------------------------------------------------
    All remaining 480+ IEEE-CIS features (V-features, D-features, C-features) follow the missingness baseline
    in PreprocessingService (imputed to NaN and processed via LightGBM's native missing-value split algorithm,
    matching the training protocol).
    """

    # Fixed conversion used only to express the amount in the unit the model was trained on (USD).
    INR_TO_USD_RATE = 1.0 / 83.0

    @classmethod
    def to_canonical_transaction(
        cls,
        amount_paise: int,
        payment_data: Optional[Dict[str, Any]] = None,
        customer_data: Optional[Dict[str, Any]] = None,
        allow_client_overrides: bool = False
    ) -> TransactionInput:
        """
        Gateway data (`payment_data`, fetched server-side from Razorpay) is authoritative.

        `customer_data` comes from the checkout client and is untrusted. By default it can
        only supply context the gateway does not have (billing region codes, device type,
        an email when the payment has none). It can never set the amount, the card
        identifier, card network/type or raw model features, because that would let the
        payer choose their own fraud score.

        `allow_client_overrides=True` restores the demo behaviour where presets from the
        client replace gateway values. Callers must label the result as a demo.
        """
        payment_data = payment_data or {}
        customer_data = customer_data or {}
        overrides = customer_data if allow_client_overrides else {}

        # 1. Amount: paise -> INR -> USD
        amount_inr = amount_paise / 100.0
        if overrides.get("TransactionAmt"):
            amount_usd = float(overrides["TransactionAmt"])
        else:
            amount_usd = max(round(amount_inr * cls.INR_TO_USD_RATE, 2), 0.01)

        # 2. Product type proxy mapping
        product_cd = overrides.get("ProductCD") or ("C" if payment_data.get("method") == "card" else "W")

        # 3. Card attributes from the gateway; missing stays missing
        card_obj = payment_data.get("card") or {}
        card4 = overrides.get("card4") or card_obj.get("network")
        card6 = overrides.get("card6") or card_obj.get("type")
        card4 = card4.lower() if isinstance(card4, str) else None
        card6 = card6.lower() if isinstance(card6, str) else None

        # 4. Email: gateway value first, client value only as a fallback
        email = payment_data.get("email") or customer_data.get("email")
        email_domain = overrides.get("P_emaildomain") or (
            email.split("@")[-1].lower() if isinstance(email, str) and "@" in email else None
        )

        # 5. Card identifier proxy derived from the gateway's last4; missing otherwise
        last4 = card_obj.get("last4")
        if overrides.get("card1"):
            card1_id = int(overrides["card1"])
        elif isinstance(last4, str) and last4.isdigit():
            card1_id = int(last4) * 10
        else:
            card1_id = None

        # 6. Raw model features are accepted only in demo override mode
        additional_features = overrides.get("additional_features") or {}

        logger.info(
            f"Adapted Razorpay payment: INR {amount_inr:.2f} -> USD {amount_usd:.2f} | "
            f"network={card4} type={card6} domain={email_domain} card1={card1_id} | "
            f"client_overrides={'ON' if allow_client_overrides else 'off'}"
        )

        return TransactionInput(
            TransactionAmt=amount_usd,
            ProductCD=product_cd,
            card1=card1_id,
            card4=card4,
            card6=card6,
            addr1=_as_float(customer_data.get("addr1")),
            addr2=_as_float(customer_data.get("addr2")),
            P_emaildomain=email_domain,
            R_emaildomain=overrides.get("R_emaildomain"),
            DeviceType=_as_device(customer_data.get("device_type")),
            DeviceInfo=payment_data.get("user_agent"),
            additional_features=additional_features
        )


def _as_float(value: Any) -> Optional[float]:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _as_device(value: Any) -> Optional[str]:
    return value if value in ("desktop", "mobile") else None


razorpay_adapter = RazorpayTransactionAdapter()
