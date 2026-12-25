#include <algorithm>
#include <cstring>
#include <fstream>
#include <iostream>
#include <sstream>

#include "antlr4-runtime.h"
#include "generated/ifccLexer.h"
#include "generated/ifccParser.h"
#include "ir/IR.h"
#include "optim/ConstantPropagation.h"
#include "optim/CopyRegChainPropagation.h"
#include "optim/DeadRegDefElimination.h"
#include "optim/OptimizationManager.h"
#include "optim/StackLayoutPass.h"
#include "optim/StoreLoadStackFold.h"
#include "optim/StoreLoadToRegister.h"
#include "optim/UnusedVariableElimination.h"
#include "visitors/CodeGenVisitor.h"

using namespace antlr4;
using namespace std;

#ifdef __APPLE__
TargetArch DEFAULT_ARCH = TargetArch::ARM64;
#else
TargetArch DEFAULT_ARCH = TargetArch::X86_64;
#endif

int main(int argc, char **argv) {
    stringstream in;
    TargetArch arch = DEFAULT_ARCH;
    const char *filename = nullptr;
    bool no_optim = false;
    bool dump_ir = false;
    vector<string> disabled_passes;

    for (int i = 1; i < argc; i++) {
        string arg = argv[i];
        if (arg == "--arch" && i + 1 < argc) {
            string archStr = argv[++i];
            if (archStr == "arm") {
                arch = TargetArch::ARM64;
            } else if (archStr == "x86") {
                arch = TargetArch::X86_64;
            }
        } else if (arg == "--dump-ir") {
            dump_ir = true;
        } else if (arg == "--nooptim") {
            no_optim = true;
        } else if (arg == "--disable-pass" && i + 1 < argc) {
            disabled_passes.push_back(argv[++i]);
        } else if (!arg.empty() && arg[0] == '-') {
            cerr << "Unknown option: " << arg << endl;
            return 1;
        } else if (filename == nullptr) {
            filename = argv[i];
        }
    }
    if (filename == nullptr) {
        cerr << "usage: ifcc [--arch arm|x86, --nooptim, --disable-pass NAME, --dump-ir] path/to/file.c" << endl;
        exit(1);
    }

    ifstream lecture(filename);
    if (!lecture.good()) {
        cerr << "error: cannot read file: " << filename << endl;
        exit(1);
    }
    in << lecture.rdbuf();

    ANTLRInputStream input(in.str());

    ifccLexer lexer(&input);
    CommonTokenStream tokens(&lexer);

    tokens.fill();

    ifccParser parser(&tokens);
    tree::ParseTree *tree = parser.axiom();

    if (parser.getNumberOfSyntaxErrors() != 0) {
        cerr << "error: syntax error during parsing" << endl;
        exit(1);
    }

    // Detect simple #include directives in the raw source so we can
    // enable implicit declarations of standard functions only when
    // the corresponding header was included.
    std::string src = in.str();
    bool include_stdio = (src.find("#include <stdio.h>") != std::string::npos) || (src.find("#include<stdio.h>") != std::string::npos);
    bool include_stdlib = (src.find("#include <stdlib.h>") != std::string::npos) || (src.find("#include<stdlib.h>") != std::string::npos);

    CodeGenVisitor v(arch, include_stdio, include_stdlib);
    v.visit(tree);
    CFG *cfg = v.getCFG();

    // Run optimizations
    optim::OptimizationManager optimizer;
    if (!no_optim) {
        optimizer.addPass(std::make_unique<optim::StackLayoutPass>());
        optimizer.addPass(std::make_unique<optim::StoreLoadStackFoldPass>());
        optimizer.addPass(std::make_unique<optim::StoreLoadToRegisterPass>());
        optimizer.addPass(std::make_unique<optim::ConstantPropagationPass>());
        optimizer.addPass(std::make_unique<optim::DeadRegDefEliminationPass>());
        optimizer.addPass(std::make_unique<optim::CopyRegChainPropagationPass>());
        optimizer.addPass(std::make_unique<optim::UnusedVariableEliminationPass>());
    }
    for (const string &name : disabled_passes) {
        const auto names = optimizer.getPassNames();
        if (!no_optim && std::find(names.begin(), names.end(), name) == names.end()) {
            cerr << "error: unknown pass: " << name << " (available:";
            for (const auto &n : names) cerr << " " << n;
            cerr << ")" << endl;
            return 1;
        }
        optimizer.disablePass(name);
    }
    optimizer.runOptimizations(cfg);
    // If the user passed --dump-ir, enable IR-as-assembly comments and dump
    if (dump_ir) {
        cfg->set_emit_ir_comments(true);
        cfg->dump_symbol_table(std::cerr);
        cfg->dump_instructions(std::cerr);
    }
    cfg->gen_asm(cout);

    return 0;
}
