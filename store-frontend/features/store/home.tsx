"use client";

import Link from "next/link";
import {useState} from "react";
import {
  ArrowLeft, ChevronLeft, ChevronRight, Grid2X2, Package, Search, ShoppingBag, UserRound,
} from "lucide-react";
import {useStoreSellerQuery, type Category, type Product} from "./api";
import {money, pathFor, Picture, primary, secondary} from "./ui";

function ArtistCard({base, product}: {base: string; product: Product}) {
  const {data: artist} = useStoreSellerQuery(String(product.store));
  return <article className="store-market-artist">
    <div className="store-highlight-ring">
      {artist?.artist_image ? <Picture src={artist.artist_image} alt="" sizes="88px"/> : <UserRound size={30} aria-hidden/>}
    </div>
    <h3>{artist?.artist_name || product.artist_name}</h3>
    {artist?.name && artist.name !== artist.artist_name && <p>{artist.name}</p>}
    <Link className={primary} href={base+`/artist/${product.store}/`}>مشاهدهٔ فروشگاه</Link>
  </article>;
}

export function MarketplaceHome({base, categories, products}: {
  base: string;
  categories: Category[];
  products: Product[];
}) {
  const [selected, setSelected] = useState(0);
  const pictured = products.filter(product => product.images[0]?.image);
  const slides = pictured.slice(0, 5);
  const slideCount = Math.max(slides.length, 1);
  const active = selected % slideCount;
  const featured = slides[active];
  const featuredVariant = featured?.variants.find(variant=>variant.available>0) ?? featured?.variants[0];
  const artistProducts = new Map<number, Product>();
  for (const product of pictured) {
    if (product.artist_name && !artistProducts.has(product.store)) artistProducts.set(product.store, product);
  }
  const artists = [...artistProducts.values()].slice(0, 8);
  const move = (offset: number) => setSelected((active + offset + slideCount) % slideCount);

  return <>
    <section className="store-market-slider" aria-roledescription="اسلایدر" aria-label="منتخب فروشگاه"
      onKeyDown={event => {
        if (slideCount < 2) return;
        if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
          event.preventDefault();
          move(event.key === "ArrowLeft" ? 1 : -1);
        }
      }}>
      <div className="store-market-slide">
        <div className="store-market-copy">
          <h1>بازارگاه اختصاصی آثار و محصولات <span>هنرمندان</span></h1>
          <p>محصولات هنرمندان را ببینید و از فروشگاه هر هنرمند خرید کنید.</p>
          <div className="store-market-actions">
            <a className={primary} href="#catalog">کاوش محصولات <ArrowLeft size={17} aria-hidden/></a>
            {artists.length > 0 && <a className={secondary} href="#market-artists"><ShoppingBag size={17} aria-hidden/> فروشگاه هنرمندان</a>}
          </div>
        </div>
        {featured && <Link className="store-market-image" href={base + pathFor(featured)} aria-label={featured.title}>
          <Picture src={featured.images[0].image} alt="" sizes="(max-width:767px) 100vw, 520px"/>
          <div className="store-market-feature" aria-live="polite">
            <div><strong>{featured.title}</strong><p>{featured.artist_name}</p></div>
            {featuredVariant && <b className="store-price">{money(featuredVariant.selling_price)}</b>}
          </div>
        </Link>}
      </div>
      {slideCount > 1 && <div className="store-slider-controls">
        <div className="store-slider-arrows">
          <button type="button" onClick={()=>move(-1)} aria-label="اسلاید قبلی"><ChevronRight size={20} aria-hidden/></button>
          <button type="button" onClick={()=>move(1)} aria-label="اسلاید بعدی"><ChevronLeft size={20} aria-hidden/></button>
        </div>
        <div className="store-slider-dots">
          {slides.map((slide, index) => <button key={slide.id} type="button" onClick={()=>setSelected(index)}
            aria-current={index === active ? "true" : undefined} aria-label={slide.title}><span/></button>)}
        </div>
      </div>}
    </section>

    {categories.length > 0 && <nav id="store-home-categories" className="store-categories store-market-categories" aria-label="دسته‌بندی کالاها">
      <a className="store-category store-category-active" href="#catalog">همهٔ محصولات</a>
      {categories.map(category => <Link key={category.code} className="store-category"
        href={base+`/category/${category.code.toLowerCase()}/`}>{category.name}</Link>)}
    </nav>}

    <section className="store-market-highlights" aria-labelledby="market-highlights-title">
      <h2 id="market-highlights-title">دسترسی سریع</h2>
      <nav className="store-highlights" aria-label="هایلایت‌های فروشگاه">
        {categories.length > 0 && <a href="#store-home-categories"><span className="store-highlight-ring"><Grid2X2 size={26} aria-hidden/></span><span>دسته‌بندی‌ها</span></a>}
        {slides.map(product => <Link key={product.id} href={base+pathFor(product)}>
          <span className="store-highlight-ring"><Picture src={product.images[0].image} alt="" sizes="80px"/></span>
          <span>{product.title}</span>
        </Link>)}
        <a href="#catalog"><span className="store-highlight-ring"><Search size={26} aria-hidden/></span><span>همهٔ محصولات</span></a>
        <Link href={base+"/account/orders/"}><span className="store-highlight-ring"><Package size={26} aria-hidden/></span><span>پیگیری سفارش</span></Link>
      </nav>
    </section>

    {artists.length > 0 && <section id="market-artists" aria-labelledby="market-artists-title">
      <h2 id="market-artists-title" className="store-market-section-title">فروشگاه هنرمندان</h2>
      <div className="store-market-artists">{artists.slice(0,4).map(product=><ArtistCard key={product.store} base={base} product={product}/>)}</div>
    </section>}
  </>;
}
