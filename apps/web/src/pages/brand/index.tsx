import { BrandPage } from "./BrandPage";
import { TemplatesGallery } from "./TemplatesGallery";

export function Page() {
  return <div className="studio-stack">
    <BrandPage />
    <TemplatesGallery />
  </div>;
}

export { BrandPage };
export { TemplatesGallery };
