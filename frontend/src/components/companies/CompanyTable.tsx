"use client";
import { useRouter } from "next/navigation";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { formatDate, formatConfidence } from "@/lib/utils";
import type { Company } from "@/types";

interface CompanyTableProps {
  companies: Company[];
}

export function CompanyTable({ companies }: CompanyTableProps) {
  const router = useRouter();

  if (companies.length === 0) {
    return (
      <div className="py-16 text-center text-sm text-muted-foreground">
        No companies discovered yet.
      </div>
    );
  }

  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Company</TableHead>
          <TableHead>Industry</TableHead>
          <TableHead>Region</TableHead>
          <TableHead>Priority</TableHead>
          <TableHead>Confidence</TableHead>
          <TableHead>Discovered</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {companies.map((c) => (
          <TableRow
            key={c.id}
            className="cursor-pointer"
            onClick={() => router.push(`/companies/${c.id}`)}
          >
            <TableCell className="font-medium">{c.company_name}</TableCell>
            <TableCell className="text-muted-foreground">{c.industry}</TableCell>
            <TableCell className="text-muted-foreground">{c.geographic_region}</TableCell>
            <TableCell>
              <Badge
                variant={
                  c.priority_score >= 0.7 ? "success"
                  : c.priority_score >= 0.4 ? "info"
                  : "muted"
                }
              >
                {c.priority_score >= 0.7 ? "High" : c.priority_score >= 0.4 ? "Medium" : "Low"}
              </Badge>
            </TableCell>
            <TableCell>{formatConfidence(c.overall_confidence_score)}</TableCell>
            <TableCell className="text-muted-foreground">{formatDate(c.qualified_at)}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}
