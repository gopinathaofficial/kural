import { BrandPage } from "./BrandPage";
import { TemplatesGallery } from "./TemplatesGallery";

export function Page() {
  return (
    <div className="space-y-10">
      <BrandPage />
      <TemplatesGallery />
    </div>
  );
}

export { BrandPage };
export { TemplatesGallery };
