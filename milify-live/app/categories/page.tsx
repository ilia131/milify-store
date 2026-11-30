import { streams } from "@/lib/service";
import { categories } from "@/lib/catalog";
import { CategoryCard, Heading } from "@/components/discovery";
export default async function Page() {
  const items = await streams();
  return (
    <>
      <Heading title="دسته‌بندی اجراها" />
      <div className="cats">
        {categories.map((name) => (
          <CategoryCard name={name} items={items} key={name} />
        ))}
      </div>
    </>
  );
}
