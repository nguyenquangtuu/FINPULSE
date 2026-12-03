import React from 'react';
import { Link } from 'react-router-dom';
import { SearchX } from 'lucide-react';

export const NotFound = () => (
  <main className="min-h-screen flex items-center justify-center bg-bg-main px-4 text-text-primary">
    <section className="w-full max-w-md rounded-2xl border border-border-subtle bg-bg-surface p-8 text-center shadow-lg">
      <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-bg-elevated text-text-secondary">
        <SearchX className="h-6 w-6" />
      </div>
      <h1 className="text-xl font-semibold">404 - Không tìm thấy trang</h1>
      <p className="mt-2 text-sm leading-6 text-text-secondary">
        Đường dẫn này không tồn tại hoặc không khả dụng.
      </p>
      <Link
        to="/"
        className="mt-6 inline-flex rounded-lg border border-border-subtle px-4 py-2 text-sm font-semibold text-text-primary hover:bg-bg-elevated"
      >
        Về trang chính
      </Link>
    </section>
  </main>
);
