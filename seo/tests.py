from django.contrib.auth import get_user_model
from django.test import TestCase

from artist_merchandise.models import Category, Product, Store, Variant
from artists.models import Artist
from .models import SEOPage


class StoreSEOTests(TestCase):
    def test_metadata_and_sitemap_exclude_hidden_products(self):
        user = get_user_model().objects.create_user(email="seo@example.test", username="seo", password="test")
        store = Store.objects.create(artist=Artist.objects.create(user=user, artistname="SEO Artist"), name="SEO Store")
        category, _ = Category.objects.get_or_create(code="CLOTHING", defaults={"name": "Clothing"})
        product = Product.objects.create(store=store, category=category, title="SEO Shirt", slug="seo-shirt",
                                         state="APPROVED", active=True)
        Variant.objects.create(product=product, sku="SEO-SHIRT", original_price=100,
                               selling_price=100, cost_price=50, artist_estimated_profit=50, stock=1)
        url = f"/api/seo/store/product/{product.pk}/"
        sitemap = "/api/seo/store/sitemap/"
        canonical = f"https://store.milify.ir/product/seo-shirt-{product.pk}"
        self.assertEqual(self.client.get(url).data["canonical"], canonical)
        urls = self.client.get(sitemap).data
        self.assertIn(canonical, urls)
        self.assertIn("https://store.milify.ir/category/clothing", urls)
        self.assertIn(f"https://store.milify.ir/artist/{store.pk}", urls)
        self.assertTrue(all(not url.endswith("/") for url in urls[1:]))
        SEOPage.objects.create(page_type="STORE_PRODUCT", object_id=str(product.pk),
                               slug="store-seo-shirt", title="Custom Store SEO", robots="noindex,follow",
                               canonical_url=canonical + "/")
        metadata = self.client.get(url).data
        self.assertEqual(metadata["title"], "Custom Store SEO")
        self.assertFalse(metadata["indexable"])
        self.assertEqual(metadata["canonical"], canonical)
        self.assertNotIn(canonical, self.client.get(sitemap).data)
        product.state = "DRAFT"
        product.save(update_fields=["state"])
        self.assertEqual(self.client.get(url).status_code, 404)
