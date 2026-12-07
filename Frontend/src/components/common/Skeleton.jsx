import React from 'react';
import { Skeleton } from '../ui/skeleton';

export { Skeleton };

export const PageSkeleton = () => (
  <div className="space-y-6">
    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
      <div className="space-y-2">
        <Skeleton className="h-6 w-40" />
        <Skeleton className="h-3.5 w-64 max-w-full" />
      </div>
      <div className="flex items-center gap-2">
        <Skeleton className="h-8 w-28" />
        <Skeleton className="h-8 w-32" />
      </div>
    </div>

    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
      {Array.from({ length: 4 }).map((_, i) => (
        <div key={i} className="bg-bg-surface border border-border-subtle rounded-lg p-4 space-y-3">
          <div className="flex items-center justify-between">
            <Skeleton className="h-3.5 w-28" />
            <Skeleton className="h-4 w-4 rounded" />
          </div>
          <Skeleton className="h-6 w-36" />
          <Skeleton className="h-3 w-24" />
        </div>
      ))}
    </div>

    <div className="bg-bg-surface border border-border-subtle rounded-lg p-5 space-y-4">
      <Skeleton className="h-4 w-44" />
      <div className="space-y-3">
        {Array.from({ length: 5 }).map((_, i) => (
          <div key={i} className="flex items-center justify-between gap-4 py-1.5">
            <div className="flex items-center gap-3 flex-1 min-w-0">
              <Skeleton className="h-8 w-8 rounded-lg shrink-0" />
              <div className="space-y-1.5 flex-1 max-w-sm">
                <Skeleton className="h-3.5 w-3/4" />
                <Skeleton className="h-2.5 w-1/2" />
              </div>
            </div>
            <Skeleton className="h-4 w-20 shrink-0" />
          </div>
        ))}
      </div>
    </div>
  </div>
);

export const MobileCardsSkeleton = ({ rows = 5 }) => (
  <>
    {Array.from({ length: rows }).map((_, i) => (
      <div key={i} className="p-3.5 space-y-2.5">
        <div className="flex items-start justify-between gap-3">
          <div className="space-y-1.5 flex-1">
            <div className="flex items-center gap-2">
              <Skeleton className="h-4 w-16 rounded-full" />
              <Skeleton className="h-3 w-24" />
            </div>
            <Skeleton className="h-3.5 w-40 max-w-full" />
          </div>
          <Skeleton className="h-4 w-24 shrink-0" />
        </div>
        <div className="flex items-center justify-between pt-1">
          <Skeleton className="h-3 w-28" />
          <div className="flex items-center gap-1.5">
            <Skeleton className="h-6 w-6 rounded" />
            <Skeleton className="h-6 w-6 rounded" />
          </div>
        </div>
      </div>
    ))}
  </>
);

export const TableRowsSkeleton = ({ rows = 6, columns = 7 }) => (
  <>
    {Array.from({ length: rows }).map((_, rIdx) => (
      <tr key={rIdx}>
        {Array.from({ length: columns }).map((__, cIdx) => (
          <td key={cIdx} className="py-3.5 px-4">
            <Skeleton
              className={`h-3.5 ${
                cIdx === columns - 1
                  ? 'w-14 ml-auto'
                  : cIdx === columns - 2
                  ? 'w-20 ml-auto'
                  : cIdx === 0
                  ? 'w-28'
                  : 'w-24'
              }`}
            />
          </td>
        ))}
      </tr>
    ))}
  </>
);

export const CardGridSkeleton = ({ count = 3, columns = 3 }) => {
  const gridCols =
    columns === 2
      ? 'grid-cols-1 md:grid-cols-2'
      : 'grid-cols-1 md:grid-cols-2 lg:grid-cols-3';
  return (
    <div className={`grid ${gridCols} gap-4`}>
      {Array.from({ length: count }).map((_, i) => (
        <div
          key={i}
          className="bg-bg-surface border border-border-subtle rounded-lg p-5 space-y-4 shadow-xs"
        >
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <Skeleton className="h-9 w-9 rounded-lg shrink-0" />
              <div className="space-y-1.5">
                <Skeleton className="h-3.5 w-28" />
                <Skeleton className="h-2.5 w-20" />
              </div>
            </div>
            <Skeleton className="h-5 w-14 rounded-full" />
          </div>
          <Skeleton className="h-6 w-36" />
          <Skeleton className="h-2 w-full rounded-full" />
          <div className="flex items-center justify-between pt-1">
            <Skeleton className="h-3 w-24" />
            <Skeleton className="h-3 w-16" />
          </div>
        </div>
      ))}
    </div>
  );
};

export const CategoryColumnsSkeleton = ({ singleColumn = false }) => (
  <div className={`grid grid-cols-1 ${singleColumn ? '' : 'md:grid-cols-2'} gap-6 items-start`}>
    {Array.from({ length: singleColumn ? 1 : 2 }).map((_, colIdx) => (
      <div key={colIdx} className="bg-bg-surface border border-border-subtle rounded-lg p-5 space-y-3">
        <div className="flex items-center justify-between mb-1">
          <Skeleton className="h-4 w-36" />
          <Skeleton className="h-6 w-6 rounded" />
        </div>
        {Array.from({ length: 4 }).map((__, rowIdx) => (
          <div key={rowIdx} className="border border-border-subtle rounded p-3 space-y-2">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <Skeleton className="h-3.5 w-3.5 rounded-full" />
                <Skeleton className="h-3.5 w-32" />
              </div>
              <div className="flex items-center gap-1">
                <Skeleton className="h-5 w-5 rounded" />
                <Skeleton className="h-5 w-5 rounded" />
              </div>
            </div>
          </div>
        ))}
      </div>
    ))}
  </div>
);

export const ListSkeleton = ({ rows = 4, card = false }) => (
  <div className={card ? 'space-y-2.5' : 'divide-y divide-border-subtle'}>
    {Array.from({ length: rows }).map((_, i) => (
      <div
        key={i}
        className={
          card
            ? 'p-4 rounded-lg border border-border-subtle bg-bg-surface flex items-start gap-3.5'
            : 'py-2.5 flex items-center justify-between gap-3'
        }
      >
        <div className="flex items-center gap-3 flex-1 min-w-0">
          <Skeleton className="h-8 w-8 rounded-lg shrink-0" />
          <div className="space-y-1.5 flex-1 min-w-0">
            <Skeleton className="h-3.5 w-44 max-w-full" />
            <Skeleton className="h-2.5 w-28 max-w-full" />
          </div>
        </div>
        <Skeleton className="h-4 w-20 shrink-0" />
      </div>
    ))}
  </div>
);
