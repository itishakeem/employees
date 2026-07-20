"use client";
import { useQuery } from "@tanstack/react-query";
import { EmployeeCard } from "@/components/employees/EmployeeCard";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import type { Employee } from "@/types";

export default function EmployeesPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["employees"],
    queryFn: () => api.get<Employee[]>("/api/employees"),
  });

  const employees = data?.data ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold">Digital Employees</h2>
        <p className="text-muted-foreground text-sm mt-1">
          {employees.length} registered employee{employees.length !== 1 ? "s" : ""}
        </p>
      </div>

      {isLoading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3].map((n) => (
            <Skeleton key={n} className="h-48 rounded-lg" />
          ))}
        </div>
      ) : employees.length === 0 ? (
        <div className="py-16 text-center text-muted-foreground">
          No employees registered yet.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {employees.map((emp) => (
            <EmployeeCard key={emp.id} employee={emp} />
          ))}
        </div>
      )}
    </div>
  );
}
