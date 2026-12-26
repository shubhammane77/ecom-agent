"""Catalog of the 7 real e-commerce & checkout sandbox websites."""

from __future__ import annotations

import os

from app.schema.models import LiveAppTarget, TestCardSpec


def get_website_registry() -> dict[str, LiveAppTarget]:
    shopify_url = os.getenv("SHOPIFY_DEV_STORE_URL", "").strip()
    webarena_url = os.getenv("WEBARENA_URL", "http://localhost:7770").strip()

    targets = [
        LiveAppTarget(
            app_id="spree_demo",
            name="Spree Commerce Live Demo",
            base_url="https://demo.spreecommerce.org",
            tier="live_demo_and_payment_sandbox",
            stack="Ruby on Rails / Hotwire Turbo Storefront",
            checkout_hurdles=[
                "Dynamic variant availability & size/color swatches",
                "Out-of-stock variant disabling & quantity limits",
                "Multi-step address -> delivery -> payment Turbo transitions",
            ],
        ),
        LiveAppTarget(
            app_id="saleor_cloud",
            name="Saleor Cloud Storefront",
            base_url="https://demo.saleor.io",
            tier="live_demo_and_payment_sandbox",
            stack="Next.js App Router + GraphQL SPA",
            checkout_hurdles=[
                "Asynchronous GraphQL cart & checkout state mutations",
                "Dynamic region / currency switching",
                "SPA client-side hydration & dummy payment completion",
            ],
        ),
        LiveAppTarget(
            app_id="stripe_elements_sandbox",
            name="Stripe Checkout & Elements Sandbox",
            base_url="https://nextjs-typescript-react-stripe-js.vercel.app",
            tier="live_demo_and_payment_sandbox",
            stack="Next.js + React Stripe.js (Cross-Origin Iframes & 3DS2)",
            checkout_hurdles=[
                "Cross-origin __privateStripeFrame payment input iframes",
                "3D Secure 2 (3DS2) bank authentication modal (card 4000 0025 0000 3155)",
                "Issuer card_declined recovery (card 4000 0000 0000 0002 -> 4242 4242 4242 4242)",
            ],
            test_cards=[
                TestCardSpec(label="Stripe Instant Success", number="4242424242424242", expected_behavior="success"),
                TestCardSpec(label="Stripe 3DS2 Authentication Modal", number="4000002500003155", expected_behavior="3ds2_challenge"),
                TestCardSpec(label="Stripe Card Declined", number="4000000000000002", expected_behavior="declined"),
            ],
        ),
        LiveAppTarget(
            app_id="shopify_partner_dev",
            name="Shopify Partner Dev Store (One-Page Checkout + Bogus Gateway)",
            base_url=shopify_url or "https://partners.shopify.com",
            tier="live_demo_and_payment_sandbox",
            stack="Shopify One-Page Checkout + Bogus Gateway",
            requires_env_var="SHOPIFY_DEV_STORE_URL",
            checkout_hurdles=[
                "Shopify One-Page Checkout dynamic shipping & tax recalculation",
                "Bogus Gateway card '1' (success), '2' (decline), '3' (gateway error)",
            ],
            test_cards=[
                TestCardSpec(label="Bogus Success", number="1", cvc="111", expected_behavior="success"),
                TestCardSpec(label="Bogus Decline", number="2", cvc="222", expected_behavior="declined"),
                TestCardSpec(label="Bogus Gateway Error", number="3", cvc="333", expected_behavior="gateway_error"),
            ],
        ),
        LiveAppTarget(
            app_id="magento_luma",
            name="Magento 2 / Luma Test Store",
            base_url="https://magento.softwaretestingboard.com",
            tier="zero_setup_qa_storefront",
            stack="Adobe Commerce / Magento 2 + KnockoutJS",
            checkout_hurdles=[
                "Mandatory size + color swatches before Add to Bag",
                "Heavy KnockoutJS async shipping-rate spinners & race conditions",
                "Guest vs signed-in address books & required carrier phone fields",
            ],
        ),
        LiveAppTarget(
            app_id="automation_exercise",
            name="Automation Exercise QA Store",
            base_url="https://automationexercise.com",
            tier="zero_setup_qa_storefront",
            stack="QA E-Commerce Storefront with Guest Traps & Invoice Checkout",
            checkout_hurdles=[
                "Mid-checkout guest trap ('Register / Login account to proceed on checkout')",
                "Cart quantity mutations & line-item verification",
                "Dummy card submission & invoice confirmation",
            ],
        ),
        LiveAppTarget(
            app_id="webarena_onestopshop",
            name="WebArena (OneStopShop Docker Magento 2)",
            base_url=webarena_url,
            tier="self_hosted_benchmark",
            stack="Self-Hosted Docker Adobe Commerce (WebArena Benchmark)",
            requires_env_var="WEBARENA_URL",
            checkout_hurdles=[
                "High-concurrency real-world product catalog without shared state or WAF blocks",
                "Bag capacity, technical attribute matching & multi-step checkout benchmarking",
            ],
        ),
    ]
    return {t.app_id: t for t in targets}


def is_website_configured(target: LiveAppTarget) -> tuple[bool, str]:
    if target.app_id == "shopify_partner_dev" and not os.getenv("SHOPIFY_DEV_STORE_URL"):
        return (
            False,
            "Set SHOPIFY_DEV_STORE_URL (and optional SHOPIFY_STOREFRONT_PASSWORD) to run against your Shopify Partner Dev Store.",
        )
    return True, "Ready"
