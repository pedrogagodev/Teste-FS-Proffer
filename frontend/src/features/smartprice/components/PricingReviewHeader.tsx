interface PricingReviewHeaderProps {
  title: string;
  badgeText: string;
  subtitle: string;
}

export function PricingReviewHeader({
  title,
  badgeText,
  subtitle,
}: PricingReviewHeaderProps) {
  return (
    <div>
      <div className="flex items-center gap-3 mb-2">
        <h1 className="text-3xl font-light text-gray-900">{title}</h1>
        <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-yellow-100 text-yellow-800">
          <span className="w-1.5 h-1.5 rounded-full bg-yellow-500 mr-1.5"></span>
          {badgeText}
        </span>
      </div>
      <p className="text-sm text-gray-500">{subtitle}</p>
    </div>
  );
}
