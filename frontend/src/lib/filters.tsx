"use client";

import React, { createContext, useContext, useState } from "react";

interface FilterContextValue {
  projectId: string;
  setProjectId: (v: string) => void;
  siteId: string;
  setSiteId: (v: string) => void;
}

const FilterContext = createContext<FilterContextValue>({
  projectId: "",
  setProjectId: () => {},
  siteId: "",
  setSiteId: () => {},
});

export function FilterProvider({ children }: { children: React.ReactNode }) {
  const [projectId, setProjectId] = useState("");
  const [siteId, setSiteId] = useState("");
  return (
    <FilterContext.Provider value={{ projectId, setProjectId, siteId, setSiteId }}>
      {children}
    </FilterContext.Provider>
  );
}

export function useFilters() {
  return useContext(FilterContext);
}
