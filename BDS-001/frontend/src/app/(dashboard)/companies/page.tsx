"use client";
import { useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { CompanyFilters } from "@/components/companies/CompanyFilters";
import { CompanyTable } from "@/components/companies/CompanyTable";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import type { Company } from "@/types";

export default function CompaniesPage() {
  const searchParams = useSearchParams();
  const q = searchParams.get("q") ?? "";
  const sort = searchParams.get("sort") ?? "qualified_at";
  const page = Number(searchParams.get("page") ?? "1");

  const { data, isLoading } = useQuery({
    queryKey: ["companies", q, sort, page],
    queryFn: () =>
      api.get<Company[]>(`/api/companies?q=${encodeURIComponent(q)}&sort=${sort}&page=${page}&limit=25`),
  });

  const companies = data?.data ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold">Companies</h2>
        <p className="text-muted-foreground text-sm mt-1">All discovered and qualified companies</p>
      </div>

      <CompanyFilters />

      <Card>
        <CardHeader>
          <CardTitle className="text-base">
            {isLoading ? "Loading…" : `${companies.length} companies`}
          </CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          {isLoading ? (
            <div className="p-4 space-y-3">
              {[1,2,3].map(n => <Skeleton key={n} className="h-12" />)}
            </div>
          ) : (
            <CompanyTable companies={companies} />
          )}
        </CardContent>
      </Card>
    </div>
  );
}
