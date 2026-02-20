interface ProductTableSkeletonProps {
  rowCount?: number;
}

export function ProductTableSkeleton({ rowCount = 4 }: ProductTableSkeletonProps) {
  return (
    <div className="space-y-3">
      {Array.from({ length: rowCount }, (_, idx) => idx).map((rowNum) => (
        <div
          key={`skeleton-${rowNum}`}
          className="bg-white rounded-xl shadow-sm border border-gray-100 p-4"
        >
          <div className="grid grid-cols-12 gap-4 items-center">
            <div className="col-span-12 md:col-span-6">
              <div className="flex items-center gap-3">
                <div className="w-12 h-12 rounded-lg bg-gray-200 animate-pulse" />
                <div className="space-y-2">
                  <div className="w-32 h-4 bg-gray-200 rounded animate-pulse" />
                  <div className="w-24 h-3 bg-gray-200 rounded animate-pulse" />
                </div>
              </div>
            </div>
            <div className="col-span-6 md:col-span-2 text-left md:text-right">
              <div className="w-20 h-4 bg-gray-200 rounded animate-pulse ml-0 md:ml-auto" />
            </div>
            <div className="col-span-6 md:col-span-2 text-right">
              <div className="flex flex-col items-end space-y-2">
                <div className="w-20 h-5 bg-gray-200 rounded animate-pulse" />
                <div className="w-12 h-3 bg-gray-200 rounded animate-pulse" />
              </div>
            </div>
            <div className="col-span-12 md:col-span-2 flex justify-start md:justify-end mt-3 md:mt-0">
              <div className="w-24 h-9 bg-gray-200 rounded animate-pulse" />
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
