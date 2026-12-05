"""
Reproducible synthetic Indian banking data generator.

Generates synthetic customers, accounts, merchants, and 100,000+ historical
transactions in INR across major Indian cities using a configurable random seed.
Supports continuous live transaction generation for real-time simulation.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional, Tuple
import uuid

import numpy as np
import pandas as pd
from faker import Faker

from app.config.logging_config import get_logger

logger = get_logger("data_generator")

INDIAN_CITIES: List[Tuple[str, str, float]] = [
    ("Mumbai", "Maharashtra", 0.24),
    ("Delhi", "Delhi", 0.20),
    ("Bengaluru", "Karnataka", 0.19),
    ("Hyderabad", "Telangana", 0.12),
    ("Pune", "Maharashtra", 0.10),
    ("Chennai", "Tamil Nadu", 0.08),
    ("Kolkata", "West Bengal", 0.04),
    ("Ahmedabad", "Gujarat", 0.03),
]

MERCHANT_CATEGORIES: Dict[str, dict] = {
    "GROCERIES": {"mean_log": 6.6, "sigma": 0.65, "risk_tier": "LOW", "weight": 0.20},
    "FOOD_DINING": {"mean_log": 6.3, "sigma": 0.70, "risk_tier": "LOW", "weight": 0.17},
    "UTILITIES": {"mean_log": 7.1, "sigma": 0.60, "risk_tier": "LOW", "weight": 0.12},
    "FUEL": {"mean_log": 7.2, "sigma": 0.50, "risk_tier": "LOW", "weight": 0.09},
    "ECOMMERCE": {"mean_log": 7.6, "sigma": 0.90, "risk_tier": "MEDIUM", "weight": 0.16},
    "HEALTHCARE": {"mean_log": 7.5, "sigma": 0.85, "risk_tier": "LOW", "weight": 0.07},
    "TRAVEL": {"mean_log": 8.4, "sigma": 0.95, "risk_tier": "MEDIUM", "weight": 0.07},
    "ELECTRONICS": {"mean_log": 9.3, "sigma": 0.85, "risk_tier": "MEDIUM", "weight": 0.06},
    "GAMING_DIGITAL": {"mean_log": 7.0, "sigma": 1.05, "risk_tier": "HIGH", "weight": 0.04},
    "LUXURY_JEWELRY": {"mean_log": 10.2, "sigma": 0.80, "risk_tier": "HIGH", "weight": 0.02},
}

MERCHANT_PREFIXES: Dict[str, List[str]] = {
    "GROCERIES": ["FreshMart", "DailyBasket", "Metro Kirana", "NatureCart", "Reliance FreshMart"],
    "FOOD_DINING": ["SpiceRoute", "Urban Tadka", "ChaiPoint Express", "Bistro Bay", "SouthKitchen"],
    "UTILITIES": ["GridPower", "MetroWater", "TeleNet", "BharatGas", "FiberLink"],
    "FUEL": ["Highway Fuels", "Metro Petro", "GreenEnergy Pump", "SpeedFuel"],
    "ECOMMERCE": ["ShopSphere", "BazaarNow", "QuickCart", "TrendVault", "IndiaMart Retail"],
    "HEALTHCARE": ["Apollo CareMart", "MedPlus Clinic", "LifeLine Diagnostics", "CareFirst Pharmacy"],
    "TRAVEL": ["SkyHopper Air", "RailConnect", "SwiftCab", "StayVista Hotels", "GoVoyage"],
    "ELECTRONICS": ["ByteZone", "CromaHub", "DigitalDepot", "TechMart"],
    "GAMING_DIGITAL": ["PlayArena", "StreamVault", "PixelStore", "CloudPlay"],
    "LUXURY_JEWELRY": ["Aura Jewels", "Heritage Gold", "Regalia Diamonds", "Kundan Atelier"],
}

CUSTOMER_SEGMENTS: List[Tuple[str, float, float]] = [
    ("RETAIL", 0.62, 1.0),
    ("AFFLUENT", 0.22, 1.8),
    ("HNI", 0.08, 3.4),
    ("SME", 0.08, 2.7),
]

PAYMENT_METHODS = ["UPI", "DEBIT_CARD", "CREDIT_CARD", "NET_BANKING", "IMPS", "NEFT", "WALLET"]
PAYMENT_WEIGHTS = [0.46, 0.16, 0.15, 0.08, 0.06, 0.04, 0.05]

METHOD_TO_CHANNELS: Dict[str, Tuple[List[str], List[float]]] = {
    "UPI": (["MOBILE", "WEB"], [0.88, 0.12]),
    "DEBIT_CARD": (["POS", "ATM", "WEB"], [0.55, 0.25, 0.20]),
    "CREDIT_CARD": (["POS", "WEB", "MOBILE"], [0.48, 0.34, 0.18]),
    "NET_BANKING": (["WEB", "MOBILE"], [0.78, 0.22]),
    "IMPS": (["MOBILE", "WEB"], [0.75, 0.25]),
    "NEFT": (["WEB", "MOBILE"], [0.85, 0.15]),
    "WALLET": (["MOBILE", "WEB"], [0.82, 0.18]),
}

# Realistic hourly activity curve (0-23 IST-style distribution)
HOURLY_WEIGHTS = np.array([
    0.008, 0.005, 0.004, 0.004, 0.006, 0.012,
    0.025, 0.042, 0.060, 0.075, 0.082, 0.078,
    0.076, 0.072, 0.065, 0.062, 0.064, 0.070,
    0.078, 0.072, 0.056, 0.036, 0.020, 0.012,
], dtype=float)
HOURLY_WEIGHTS = HOURLY_WEIGHTS / HOURLY_WEIGHTS.sum()


@dataclass
class GeneratedEntities:
    """Container holding generated normalized entity DataFrames."""

    customers: pd.DataFrame
    accounts: pd.DataFrame
    merchants: pd.DataFrame
    transactions: pd.DataFrame


class SyntheticBankingDataGenerator:
    """Seeded synthetic generator for Indian banking customers, accounts, merchants, and transactions."""

    def __init__(self, seed: int = 42) -> None:
        self.seed = seed
        self.rng = np.random.default_rng(seed)
        self.faker = Faker("en_IN")
        self.faker.seed_instance(seed)

    def generate_customers(self, count: int = 2500) -> pd.DataFrame:
        """Generate synthetic Indian banking customers with home city and spend tier."""
        cities = [c[0] for c in INDIAN_CITIES]
        city_states = {c[0]: c[1] for c in INDIAN_CITIES}
        city_probs = [c[2] for c in INDIAN_CITIES]

        segments = [s[0] for s in CUSTOMER_SEGMENTS]
        seg_probs = [s[1] for s in CUSTOMER_SEGMENTS]
        seg_mults = {s[0]: s[2] for s in CUSTOMER_SEGMENTS}

        chosen_cities = self.rng.choice(cities, size=count, p=city_probs)
        chosen_segments = self.rng.choice(segments, size=count, p=seg_probs)

        rows = []
        now = datetime.now(timezone.utc)
        for idx in range(1, count + 1):
            cust_id = f"CUST_{idx:06d}"
            name = self.faker.name()
            seg = str(chosen_segments[idx - 1])
            city = str(chosen_cities[idx - 1])
            base_spend = float(self.rng.uniform(18000, 65000)) * seg_mults[seg]
            rows.append(
                {
                    "customer_id": cust_id,
                    "full_name": name,
                    "email": f"user{idx:06d}@synthetic-bank.example",
                    "phone": f"+91-9{self.rng.integers(100000000, 999999999)}",
                    "city": city,
                    "state": city_states[city],
                    "customer_segment": seg,
                    "avg_monthly_spend": round(base_spend, 2),
                    "is_active": True,
                    "created_at": now - timedelta(days=int(self.rng.integers(120, 900))),
                }
            )
        return pd.DataFrame(rows)

    def generate_accounts(self, customers_df: pd.DataFrame) -> pd.DataFrame:
        """Generate 1 to 2 logically linked accounts per customer."""
        rows = []
        acc_counter = 1
        now = datetime.now(timezone.utc)

        for _, cust in customers_df.iterrows():
            num_accounts = 2 if (cust["customer_segment"] in ("AFFLUENT", "HNI", "SME") and self.rng.random() < 0.55) else 1
            for slot in range(num_accounts):
                if cust["customer_segment"] == "SME" and slot == 0:
                    acc_type = "CURRENT"
                elif slot == 1:
                    acc_type = str(self.rng.choice(["CREDIT_LINE", "SAVINGS"], p=[0.65, 0.35]))
                else:
                    acc_type = str(self.rng.choice(["SAVINGS", "SALARY"], p=[0.65, 0.35]))

                balance_base = {
                    "RETAIL": (8500, 180000),
                    "AFFLUENT": (75000, 650000),
                    "HNI": (350000, 3500000),
                    "SME": (120000, 1800000),
                }[cust["customer_segment"]]
                balance = round(float(self.rng.uniform(*balance_base)), 2)

                rows.append(
                    {
                        "account_id": f"ACC_{acc_counter:06d}",
                        "customer_id": cust["customer_id"],
                        "account_number_masked": f"XXXX-XXXX-{self.rng.integers(1000, 9999)}",
                        "account_type": acc_type,
                        "currency": "INR",
                        "current_balance": balance,
                        "account_status": "ACTIVE" if self.rng.random() < 0.985 else "DORMANT",
                        "opened_at": now - timedelta(days=int(self.rng.integers(90, 850))),
                    }
                )
                acc_counter += 1
        return pd.DataFrame(rows)

    def generate_merchants(self, count: int = 250) -> pd.DataFrame:
        """Generate synthetic Indian merchants across 10 realistic categories."""
        categories = list(MERCHANT_CATEGORIES.keys())
        cat_weights = [MERCHANT_CATEGORIES[c]["weight"] for c in categories]
        cities = [c[0] for c in INDIAN_CITIES]
        city_probs = [c[2] for c in INDIAN_CITIES]

        chosen_cats = self.rng.choice(categories, size=count, p=cat_weights)
        chosen_cities = self.rng.choice(cities, size=count, p=city_probs)

        rows = []
        for idx in range(1, count + 1):
            cat = str(chosen_cats[idx - 1])
            city = str(chosen_cities[idx - 1])
            prefix = str(self.rng.choice(MERCHANT_PREFIXES[cat]))
            rows.append(
                {
                    "merchant_id": f"MER_{idx:05d}",
                    "merchant_name": f"{prefix} {city} #{idx:03d}",
                    "merchant_category": cat,
                    "city": city,
                    "risk_tier": MERCHANT_CATEGORIES[cat]["risk_tier"],
                    "is_active": True,
                }
            )
        return pd.DataFrame(rows)

    def _round_inr(self, val: float) -> Decimal:
        clamped = max(10.0, min(val, 2500000.0))
        return Decimal(str(clamped)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def generate_transactions(
        self,
        customers_df: pd.DataFrame,
        accounts_df: pd.DataFrame,
        merchants_df: pd.DataFrame,
        count: int = 100000,
        days_back: int = 90,
        end_time: Optional[datetime] = None,
        start_seq: int = 1,
        is_live: bool = False,
    ) -> pd.DataFrame:
        """
        Generate `count` realistic synthetic transactions with logical customer-account-merchant
        relationships, temporal patterns, channel failure profiles, and injected anomalies.
        """
        anchor_end = end_time or datetime.now(timezone.utc)

        # Pre-index customer accounts & home cities for O(1) lookup
        cust_ids = customers_df["customer_id"].to_numpy()
        cust_city_map = dict(zip(customers_df["customer_id"], customers_df["city"]))
        cust_seg_map = dict(zip(customers_df["customer_id"], customers_df["customer_segment"]))
        seg_mults = {s[0]: s[2] for s in CUSTOMER_SEGMENTS}

        acc_by_cust: Dict[str, List[str]] = (
            accounts_df.groupby("customer_id")["account_id"].apply(list).to_dict()
        )
        cust_primary_device = {
            cid: f"DEV_{idx:06d}_A" for idx, cid in enumerate(cust_ids, start=1)
        }

        merch_ids = merchants_df["merchant_id"].to_numpy()
        merch_cat_map = dict(zip(merchants_df["merchant_id"], merchants_df["merchant_category"]))

        cities_all = [c[0] for c in INDIAN_CITIES]

        # Vectorized sampling for speed (100k rows in ~1-2s)
        sampled_custs = self.rng.choice(cust_ids, size=count)
        sampled_merchs = self.rng.choice(merch_ids, size=count)
        sampled_methods = self.rng.choice(PAYMENT_METHODS, size=count, p=PAYMENT_WEIGHTS)

        if is_live:
            offsets_sec = self.rng.integers(0, 5, size=count)
            timestamps = [anchor_end - timedelta(seconds=int(s)) for s in offsets_sec]
        else:
            day_offsets = self.rng.integers(0, days_back, size=count)
            hours = self.rng.choice(np.arange(24), size=count, p=HOURLY_WEIGHTS)
            minutes = self.rng.integers(0, 60, size=count)
            seconds = self.rng.integers(0, 60, size=count)
            base_day = anchor_end.replace(minute=0, second=0, microsecond=0)
            timestamps = []
            for d, h, m, s in zip(day_offsets, hours, minutes, seconds):
                candidate_ts = (base_day - timedelta(days=int(d))).replace(hour=int(h)) + timedelta(
                    minutes=int(m), seconds=int(s)
                )
                if candidate_ts > anchor_end:
                    candidate_ts -= timedelta(days=1)
                timestamps.append(candidate_ts)

        # Anomaly injection masks (~2.5% total unusual patterns)
        anomaly_flags = self.rng.random(size=count)
        burst_indices = set(self.rng.choice(count, size=max(1, int(count * 0.008)), replace=False))

        records: List[dict] = []
        for i in range(count):
            cid = str(sampled_custs[i])
            mid = str(sampled_merchs[i])
            cat = merch_cat_map[mid]
            method = str(sampled_methods[i])
            acc_id = str(self.rng.choice(acc_by_cust[cid]))
            ts = timestamps[i]

            channels, ch_probs = METHOD_TO_CHANNELS[method]
            channel = str(self.rng.choice(channels, p=ch_probs))

            # Amount driven by merchant category + customer segment + weekend dining/travel bump
            cat_cfg = MERCHANT_CATEGORIES[cat]
            raw_amount = float(self.rng.lognormal(mean=cat_cfg["mean_log"], sigma=cat_cfg["sigma"]))
            raw_amount *= (0.7 + 0.3 * seg_mults[cust_seg_map[cid]])
            if ts.weekday() >= 5 and cat in ("FOOD_DINING", "TRAVEL", "ECOMMERCE"):
                raw_amount *= 1.18

            home_city = cust_city_map[cid]
            loc_city = home_city
            device_id = cust_primary_device[cid]

            # Inject realistic anomaly scenarios (~2.5%)
            flag = float(anomaly_flags[i])
            if flag < 0.006:
                # Combined multi-factor anomaly (amount spike + unfamiliar city + new device)
                raw_amount *= float(self.rng.uniform(5.5, 10.0))
                other_cities = [c for c in cities_all if c != home_city]
                loc_city = str(self.rng.choice(other_cities))
                device_id = f"DEV_NEW_{self.rng.integers(10000, 99999)}"
            elif flag < 0.012:
                # Amount spike (4x - 9x)
                raw_amount *= float(self.rng.uniform(4.0, 9.0))
            elif flag < 0.018:
                # Out-of-home-city + new device
                other_cities = [c for c in cities_all if c != home_city]
                loc_city = str(self.rng.choice(other_cities))
                device_id = f"DEV_NEW_{self.rng.integers(10000, 99999)}"
            elif flag < 0.025:
                # High amount + unseen device
                raw_amount *= float(self.rng.uniform(3.2, 6.0))
                device_id = f"DEV_NEW_{self.rng.integers(10000, 99999)}"

            # Refunds (~2.2% on ecommerce/travel/electronics)
            is_refund = cat in ("ECOMMERCE", "TRAVEL", "ELECTRONICS") and self.rng.random() < 0.035
            tx_type = "CREDIT" if is_refund else "DEBIT"

            # Method-specific failure & processing time profiles
            fail_prob = {
                "UPI": 0.045,
                "DEBIT_CARD": 0.055,
                "CREDIT_CARD": 0.040,
                "NET_BANKING": 0.075,
                "IMPS": 0.060,
                "NEFT": 0.035,
                "WALLET": 0.050,
            }[method]
            # Slight peak-hour degradation
            if 18 <= ts.hour <= 21:
                fail_prob += 0.015

            r_status = self.rng.random()
            if r_status < fail_prob:
                status = "FAILED"
                proc_ms = int(self.rng.integers(450, 4200))
            elif r_status < fail_prob + 0.025:
                status = "PENDING"
                proc_ms = int(self.rng.integers(800, 6500))
            else:
                status = "SUCCESS"
                base_ms = 180 if method in ("UPI", "WALLET") else 340
                proc_ms = int(max(45, self.rng.normal(base_ms, 85)))

            tx_id = (
                f"TXN_{uuid.uuid4().hex[:16].upper()}"
                if is_live
                else f"TXN_{start_seq + i:09d}"
            )

            records.append(
                {
                    "transaction_id": tx_id,
                    "customer_id": cid,
                    "account_id": acc_id,
                    "merchant_id": mid,
                    "tx_timestamp": ts,
                    "amount": self._round_inr(raw_amount),
                    "currency": "INR",
                    "payment_method": method,
                    "transaction_type": tx_type,
                    "location_city": loc_city,
                    "device_id": device_id,
                    "channel": channel,
                    "transaction_status": status,
                    "processing_time_ms": proc_ms,
                    "is_refund": is_refund,
                    "is_simulated": True,
                }
            )

        # Inject velocity bursts: cluster selected records within 3-minute windows of prior customer tx
        if not is_live and len(records) > 20:
            last_customer_ts: Dict[str, datetime] = {}
            for idx in sorted(burst_indices):
                rec = records[idx]
                cid = rec["customer_id"]
                if cid in last_customer_ts:
                    rec["tx_timestamp"] = min(
                        anchor_end,
                        last_customer_ts[cid] + timedelta(seconds=int(self.rng.integers(20, 240))),
                    )
                last_customer_ts[cid] = rec["tx_timestamp"]

        df = pd.DataFrame(records)
        df.sort_values("tx_timestamp", inplace=True)
        df.reset_index(drop=True, inplace=True)
        return df

    def generate_full_dataset(
        self,
        customer_count: int = 2500,
        merchant_count: int = 250,
        transaction_count: int = 100000,
    ) -> GeneratedEntities:
        """Generate complete normalized entity dataset for historical loading."""
        logger.info(
            "Generating synthetic dataset: customers=%d, merchants=%d, transactions=%d, seed=%d",
            customer_count,
            merchant_count,
            transaction_count,
            self.seed,
        )
        customers_df = self.generate_customers(customer_count)
        accounts_df = self.generate_accounts(customers_df)
        merchants_df = self.generate_merchants(merchant_count)
        tx_df = self.generate_transactions(
            customers_df=customers_df,
            accounts_df=accounts_df,
            merchants_df=merchants_df,
            count=transaction_count,
        )
        return GeneratedEntities(
            customers=customers_df,
            accounts=accounts_df,
            merchants=merchants_df,
            transactions=tx_df,
        )
