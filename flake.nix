{
  description = "Orvexa: individually cached uv workspace, editable development";
  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-25.11";
    pyproject-nix = {
      url = "github:pyproject-nix/pyproject.nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    uv2nix = {
      url = "github:pyproject-nix/uv2nix";
      inputs.nixpkgs.follows = "nixpkgs";
      inputs.pyproject-nix.follows = "pyproject-nix";
    };
    pyproject-build-systems = {
      url = "github:pyproject-nix/build-system-pkgs";
      inputs.nixpkgs.follows = "nixpkgs";
      inputs.pyproject-nix.follows = "pyproject-nix";
      inputs.uv2nix.follows = "uv2nix";
    };
  };
  outputs = { self, nixpkgs, pyproject-nix, uv2nix, pyproject-build-systems, ... }:
    let
      system = "x86_64-linux";
      pkgs = import nixpkgs { inherit system; };
      inherit (pkgs) lib;
      python = pkgs.python312;
      workspace = uv2nix.lib.workspace.loadWorkspace { workspaceRoot = ./.; };
      overlay = workspace.mkPyprojectOverlay { sourcePreference = "wheel"; };
      pythonSet = (pkgs.callPackage pyproject-nix.build.packages { inherit python; }).overrideScope
        (lib.composeManyExtensions [
          pyproject-build-systems.overlays.wheel
          overlay
          (final: prev: {
            orvexa = prev.orvexa.overrideAttrs (old: {
              nativeBuildInputs = (old.nativeBuildInputs or []) ++ final.resolveBuildSystem { hatchling = []; editables = []; };
            });
          })
        ]);
      editable = pythonSet.overrideScope (workspace.mkEditablePyprojectOverlay {
        root = "$REPO_ROOT";
      });
      runtime = pythonSet.mkVirtualEnv "orvexa-runtime" workspace.deps.default;
      dev = editable.mkVirtualEnv "orvexa-dev" workspace.deps.all;
    in {
      packages.${system} = {
        default = runtime;
        pydantic = pythonSet.pydantic;
        pytest = pythonSet.pytest;
      };
      apps.${system}.default = { type = "app"; program = "${runtime}/bin/orvexa"; };
      devShells.${system} = {
        bootstrap = pkgs.mkShell {
          packages = [ python pkgs.uv pkgs.git ];
          env = { UV_PYTHON = python.interpreter; UV_PYTHON_DOWNLOADS = "never"; };
        };
        default = pkgs.mkShell {
          packages = [ dev pkgs.uv pkgs.git ];
          env = {
            UV_NO_SYNC = "1";
            UV_PYTHON = python.interpreter;
            UV_PYTHON_DOWNLOADS = "never";
          };
          shellHook = ''
            unset PYTHONPATH
            export REPO_ROOT="$(git rev-parse --show-toplevel)"
          '';
        };
      };
    };
}
