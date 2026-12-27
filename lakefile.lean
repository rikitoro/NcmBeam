import Lake
open Lake DSL

package "NcmBeam" where
  version := v!"0.1.0"

@[default_target]
lean_lib «NcmBeam» where
  -- add library configuration options here

lean_lib Challenge

@[default_target]
lean_lib Solution
