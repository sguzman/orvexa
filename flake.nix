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
            pycairo = prev.pycairo.overrideAttrs (old: {
              nativeBuildInputs = (old.nativeBuildInputs or []) ++ [ pkgs.pkg-config pkgs.ninja ] ++ final.resolveBuildSystem { meson-python = []; };
              buildInputs = (old.buildInputs or []) ++ [ pkgs.cairo ];
            });
            pygobject = prev.pygobject.overrideAttrs (old: {
              nativeBuildInputs = (old.nativeBuildInputs or []) ++ [ pkgs.pkg-config pkgs.ninja ] ++ final.resolveBuildSystem { meson-python = []; };
              buildInputs = (old.buildInputs or []) ++ [ pkgs.glib pkgs.gobject-introspection pkgs.cairo pkgs.libffi final.pycairo ];
              preBuild = (old.preBuild or "") + ''
                export CFLAGS="-I${final.pycairo}/${python.sitePackages}/cairo/include $CFLAGS"
              '';
            });
            orvexa = prev.orvexa.overrideAttrs (old: {
              nativeBuildInputs = (old.nativeBuildInputs or []) ++ final.resolveBuildSystem { hatchling = []; editables = []; };
            });
          })
        ]);
      editable = pythonSet.overrideScope (workspace.mkEditablePyprojectOverlay {
        root = "$REPO_ROOT";
      });
      runtime = pythonSet.mkVirtualEnv "orvexa-runtime" workspace.deps.default;
      giPath = lib.makeSearchPath "lib/girepository-1.0" (map lib.getLib [ pkgs.gtk4 pkgs.glib pkgs.gobject-introspection pkgs.pango pkgs.gdk-pixbuf pkgs.graphene pkgs.harfbuzz pkgs.cairo ]);
      desktop = pkgs.runCommand "orvexa-desktop" { nativeBuildInputs = [ pkgs.makeWrapper pkgs.wrapGAppsHook4 ]; buildInputs = [ pkgs.gtk4 pkgs.gobject-introspection ]; } ''
        mkdir -p $out/bin
        makeWrapper ${runtime}/bin/orvexa-desktop $out/bin/orvexa-desktop "''${gappsWrapperArgs[@]}" --prefix GI_TYPELIB_PATH : "${giPath}"
      '';
      evalRoot = ./. + "/evaluation/omnigent";
      evalWorkspace = uv2nix.lib.workspace.loadWorkspace { workspaceRoot = evalRoot; };
      evalSet = (pkgs.callPackage pyproject-nix.build.packages { inherit python; }).overrideScope
        (lib.composeManyExtensions [ pyproject-build-systems.overlays.wheel
          (evalWorkspace.mkPyprojectOverlay { sourcePreference = "wheel"; }) ]);
      evalRuntime = evalSet.mkVirtualEnv "omnigent-evaluation" evalWorkspace.deps.default;
      ohWorkspace = uv2nix.lib.workspace.loadWorkspace { workspaceRoot = ./. + "/evaluation/openhands"; };
      ohSet = (pkgs.callPackage pyproject-nix.build.packages { inherit python; }).overrideScope
        (lib.composeManyExtensions [ pyproject-build-systems.overlays.wheel
          (ohWorkspace.mkPyprojectOverlay { sourcePreference = "wheel"; })
          (final: prev: {
            func-timeout = prev.func-timeout.overrideAttrs (old: {
              nativeBuildInputs = (old.nativeBuildInputs or []) ++ final.resolveBuildSystem { setuptools = []; wheel = []; };
            });
          }) ]);
      ohRuntime = ohSet.mkVirtualEnv "openhands-evaluation" ohWorkspace.deps.default;
      dev = editable.mkVirtualEnv "orvexa-dev" workspace.deps.all;
    in {
      packages.${system} = {
        default = runtime;
        desktop = desktop;
        omnigent-evaluation = evalRuntime;
        openhands-evaluation = ohRuntime;
        pygobject = pythonSet.pygobject;
        pydantic = pythonSet.pydantic;
        pytest = pythonSet.pytest;
      };
      apps.${system} = {
        default = { type = "app"; program = "${runtime}/bin/orvexa"; };
        desktop = { type = "app"; program = "${desktop}/bin/orvexa-desktop"; };
      };
      devShells.${system} = {
        bootstrap = pkgs.mkShell {
          packages = [ python pkgs.uv pkgs.git ];
          env = { UV_PYTHON = python.interpreter; UV_PYTHON_DOWNLOADS = "never"; };
        };
        default = pkgs.mkShell {
          packages = [ dev pkgs.uv pkgs.git pkgs.gtk4 pkgs.gobject-introspection ];
          inputsFrom = [ desktop ];
          env = {
            GI_TYPELIB_PATH = giPath;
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
