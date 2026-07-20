"use client";
import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useState } from "react";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

export function CompanyFilters() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [search, setSearch] = useState(searchParams.get("q") ?? "");

  const update = useCallback(
    (key: string, value: string) => {
      const params = new URLSearchParams(searchParams.toString());
      if (value && value !== "all") {
        params.set(key, value);
      } else {
        params.delete(key);
      }
      params.delete("page");
      router.push(`?${params.toString()}`);
    },
    [router, searchParams],
  );

  // Debounce search
  const handleSearch = useCallback(
    (value: string) => {
      setSearch(value);
      const timeout = setTimeout(() => update("q", value), 300);
      return () => clearTimeout(timeout);
    },
    [update],
  );

  return (
    <div className="flex flex-wrap gap-3">
      <Input
        className="w-64"
        placeholder="Search companies…"
        value={search}
        onChange={(e) => handleSearch(e.target.value)}
      />
      <Select
        value={searchParams.get("sort") ?? "qualified_at"}
        onValueChange={(v) => update("sort", v)}
      >
        <SelectTrigger className="w-44">
          <SelectValue placeholder="Sort by" />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value="qualified_at">Discovery Date</SelectItem>
          <SelectItem value="priority_score">Priority Score</SelectItem>
          <SelectItem value="confidence">Confidence</SelectItem>
        </SelectContent>
      </Select>
    </div>
  );
}
