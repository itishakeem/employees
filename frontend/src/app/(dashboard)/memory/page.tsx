"use client";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import type { MemoryLayerName } from "@/types";

const LAYERS: { key: MemoryLayerName; label: string; description: string }[] = [
  { key: "working", label: "Working", description: "Current session context for the active assignment" },
  { key: "episodic", label: "Episodic", description: "Records of all past discoveries" },
  { key: "longterm", label: "Long-Term", description: "Digital Employee Library, ICP definitions, industry patterns" },
  { key: "semantic", label: "Semantic", description: "Business terminology and operational best practices" },
];

function LayerContent({ layer }: { layer: MemoryLayerName }) {
  const [search, setSearch] = useState("");
  const { data, isLoading } = useQuery({
    queryKey: ["memory", layer],
    queryFn: () => api.get<unknown>(`/api/memory/${layer}`),
  });

  const rawData = data?.data;
  const json = JSON.stringify(rawData, null, 2);
  const filtered = search
    ? json.split("\n").filter((line) => line.toLowerCase().includes(search.toLowerCase())).join("\n")
    : json;

  return (
    <div className="space-y-3">
      <Input
        placeholder="Search within this layer…"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        className="max-w-sm"
      />
      {isLoading ? (
        <Skeleton className="h-64" />
      ) : (
        <pre className="text-xs bg-muted rounded-md p-4 overflow-auto max-h-96 whitespace-pre-wrap">
          {filtered || "No data"}
        </pre>
      )}
    </div>
  );
}

export default function MemoryPage() {
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold">Memory Explorer</h2>
        <p className="text-muted-foreground text-sm mt-1">
          Internal debug view of all four BDS-001 memory layers
        </p>
      </div>

      <Tabs defaultValue="working">
        <TabsList>
          {LAYERS.map((l) => (
            <TabsTrigger key={l.key} value={l.key}>{l.label}</TabsTrigger>
          ))}
        </TabsList>
        {LAYERS.map((l) => (
          <TabsContent key={l.key} value={l.key}>
            <Card>
              <CardHeader>
                <CardTitle className="text-sm">{l.label} Memory</CardTitle>
                <p className="text-xs text-muted-foreground">{l.description}</p>
              </CardHeader>
              <CardContent>
                <LayerContent layer={l.key} />
              </CardContent>
            </Card>
          </TabsContent>
        ))}
      </Tabs>
    </div>
  );
}
