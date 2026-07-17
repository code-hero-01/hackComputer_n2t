from enum import Enum, auto
import sys, os
import regex as re


KEYWORDS = {'class', 'constructor', 'function', 'method', 'field', 'static', 'var', 'int', 'char', 'boolean', 'void', 'true', 'false', 'null', 'this', 'let', 'do', 'if', 'else', 'while', 'return'}
SYMBOLS = {'{', '}', '(', ')', '[', ']', '.', ',', ';', '+', '-', '*', '/', '&', '|', '<', '>', '=', '~'}
BINARY_ARITHMETIC = {'+': 'add', '-': 'sub', '=': 'eq', '>': 'gt', '<': 'lt', '&': 'and', '|': 'or'}
SEGMENT = {"static": "static", "field": "this", "arg": "argument", "var": "local"}

class Tokenizer:
    def __init__(self, input_file):
        self.text = input_file.read()
        self.tokens = self._tokenize()
        self.index = 0
        self.curr_token = None

    def _tokenize(self):
        text = self.text
        
        # remove comments
        text = re.sub(r"//.*", "", text)
        text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    
        # lexical elements of jack
        keywords_part = r"|".join(KEYWORDS)
        symbols_part = r"|".join(map(re.escape, SYMBOLS))
        integer_part = r"\d+"
        string_part = r'"[^"\n]*"'
        identifier_part = r"[A-Za-z_]\w*"

        pattern = rf"""
                (?P<keyword>\b(?:{keywords_part})\b)
                |(?P<symbol>{symbols_part})
                |(?P<integerConstant>\b{integer_part}\b)
                |(?P<stringConstant>{string_part})
                |(?P<identifier>\b{identifier_part}\b)
            """

        tokens = []
        for m in re.finditer(pattern, text, re.VERBOSE):
            if m.lastgroup == "stringConstant":
                tokens.append((m.lastgroup, m.group()[1:-1]))   # remove quotes
            elif m.group().isdigit():
                if 0 <= int(m.group()) <= 32767:
                    tokens.append((m.lastgroup, m.group()))
                else:
                    raise Exception(f"Integer value {m.group()} not in range [-32767, 32767]")
            else:
                tokens.append((m.lastgroup, m.group()))
        return tokens 

    def hasMoreTokens(self):
        return self.index < len(self.tokens)

    def advance(self):
        if self.hasMoreTokens():
            self.curr_token = self.tokens[self.index]
            self.index += 1
        else:
            self.curr_token = None

    def tokenType(self):
        return self.curr_token[0]
    
    def tokenVal(self):
        return self.curr_token[1]

    def keyWord(self):
        if self.tokenType() == "keyword":
            return self.curr_token[1]
        return None    
    
    def symbol(self):
        if self.tokenType() == "symbol":
            return self.curr_token[1]
        return None
    
    def identifier(self):
        if self.tokenType() == "identifier":
            return self.curr_token[1]
        return None
    
    def intVal(self):
        if self.tokenType() == "integerConstant":
            return self.curr_token[1]
        return None
    
    def stringVal(self):
        if self.tokenType() == "stringConstant":
            return self.curr_token[1]
        return None

class SymbolTable:
    def __init__(self):
        self.class_table = {}
        self.subroutine_table = {}
        self.counts = {
            "static": 0,
            "field": 0,
            "arg": 0,
            "var": 0
        }

    # Starts a new subroutine scope (i.e., resets the subroutine’s symbol table)
    def startSubroutine(self):
        self.subroutine_table = {}
        self.counts["arg"] = 0
        self.counts["var"] = 0
    
    # Defines a new identifier of a given name, type, and kind and assigns it a running index. STATIC and FIELD identifiers have a class scope, while ARG and VAR identifiers have a subroutine scope.
    def define(self, name, type, kind):
        if kind == "static":
            self.class_table[name] = (type, kind, self.counts["static"])
            self.counts["static"] += 1
        elif kind == "field":
            self.class_table[name] = (type, kind, self.counts["field"])
            self.counts["field"] += 1
        elif kind == "arg":
            self.subroutine_table[name] = (type, kind, self.counts["arg"])
            self.counts["arg"] += 1
        elif kind == "var":
            self.subroutine_table[name] = (type, kind, self.counts["var"])
            self.counts["var"] += 1

    # Returns the number of variables of the given kind already defined in the current scope
    def varCount(self, kind):
        return self.counts[kind]

    # Returns the kind of the named identifier in the current scope. If the identifier is unknown in the current scope, returns NONE
    def kindOf(self, name):
        if name in self.subroutine_table:
            return self.subroutine_table[name][1]
        elif name in self.class_table:
            return self.class_table[name][1]
        else:
            return None

    # Returns the type of the named identifier in the current scope
    def typeOf(self, name):
        if name in self.subroutine_table:
            return self.subroutine_table[name][0]
        elif name in self.class_table:
            return self.class_table[name][0]
        else:
            return None

    # Returns the index assigned to the named identifier
    def indexOf(self, name):
        if name in self.subroutine_table:
            return self.subroutine_table[name][2]
        elif name in self.class_table:
            return self.class_table[name][2]
        else:
            return None

class CompilationEngine:
    def __init__(self, tokenizer, output_file):
        self.tok = tokenizer
        self.tok.advance()
        self.output_file = output_file
        self.VM = VMWrite(output_file)
        self.symbol_table = SymbolTable()
        self._label_i = -1
        self.class_name = ''

    def _eat(self, expected_token):
        if expected_token == "identifier":
            if not self.tok.tokenType() == "identifier":
                raise Exception(f"Unexpected token: {self.tok.tokenVal()}")
        elif expected_token != self.tok.tokenVal():
            raise Exception(f"Expected {expected_token}, got {self.tok.tokenVal()}")
        
        self.tok.advance()

    def _lookup(self, name):
        if name in self.symbol_table.class_table or name in self.symbol_table.subroutine_table:
            return self.symbol_table.typeOf(name), self.symbol_table.kindOf(name), self.symbol_table.indexOf(name)
        else:
            raise Exception(f"Undefined variable of name: {name}") 
        
    def _label(self, label_name):
        self._label_i += 1
        return f"{self.class_name}_{label_name}_{self._label_i}"
            
    def _parse_type(self):
        if self.tok.tokenVal() in ["int", "boolean", "char"]:
            self._eat(self.tok.tokenVal())
        else:
            self._eat("identifier")

    # 'class' className '{' classVarDec* subroutineDec* '}'
    def compileClass(self):
        self._eat("class")
        
        # className
        self.class_name = self.tok.tokenVal()
        self._eat("identifier")
        self.output_file.write(f"// Compiled {self.class_name}.jack:\n")
        
        self._eat("{")
        while self.tok.tokenVal() in ["static", "field"]:
            self.compileClassVarDec()
        
        # subroutineDec*
        while self.tok.tokenVal() in ["constructor", "function", "method"]:
            self.compileSubroutine()
        
        self._eat("}")

    # ('static' | 'field') type varName (',' varName)* ';'
    def compileClassVarDec(self):        
        # 'static' or 'field'
        kind = self.tok.tokenVal()
        self._eat(self.tok.tokenVal())  
        
        # type: 'int' | 'char' | 'boolean' | className
        type = self.tok.tokenVal()
        self._parse_type()

        # varName
        self.symbol_table.define(self.tok.tokenVal(), type, kind)
        self._eat("identifier")
        
        # (',' varName)*
        while self.tok.tokenVal() == ',':
            self._eat(',')
            self.symbol_table.define(self.tok.tokenVal(), type, kind)
            self._eat("identifier")
        
        self._eat(";")

    # ('constructor' | 'function' | 'method') ('void' | type) subroutineName '(' parameterList ')' subroutineBody
    def compileSubroutine(self):
        self.symbol_table.startSubroutine()

        # ('constructor' | 'function' | 'method')
        subroutine_type  = self.tok.tokenVal()
        if subroutine_type in ["constructor", "function", "method"]:
            if subroutine_type == "method":
                self.symbol_table.define("this", self.class_name, "arg")
            
            self._eat(self.tok.tokenVal())
        else:
            raise Exception(f"Unexpected subroutine: {self.tok.tokenVal()}")
        
        # ('void' | type)
        if self.tok.tokenVal() in ["void", "int", "boolean", "char"]: 
            self._eat(self.tok.tokenVal())
        else:
            self._eat("identifier")

        # subroutineName
        function_name = f"{self.class_name}.{self.tok.tokenVal()}"
        self._eat("identifier")

        self._eat("(") 
        
        # parameterList
        self.compileParameterList() 

        self._eat(")")

        # subroutineBody: '{' varDec* statements '}'
        self._eat("{")

        # varDec*
        while self.tok.tokenVal() == "var":
            self.compileVarDec()
        
        nLocals = self.symbol_table.varCount("var")
        self.VM.writeFunction(function_name, nLocals)

        if subroutine_type == "constructor":
            # allocate memory for object (field variables) if constructor:
            self.VM.writePush("constant", self.symbol_table.varCount("field"))
            self.VM.writeCall("Memory.alloc", 1)
            self.VM.writePop("pointer", 0)
        
        elif subroutine_type == "method":
             # associate "this" with the passed object
            self.VM.writePush("argument", 0)
            self.VM.writePop("pointer", 0)

        # statements
        self.compileStatements()

        self._eat("}")

    # ((type varName) (',' type varName)*)?
    def compileParameterList(self):        
        if self.tok.tokenVal() != ')':
            # type
            type = self.tok.tokenVal()
            self._parse_type()

            # varName
            self.symbol_table.define(self.tok.tokenVal(), type, "arg")
            self._eat("identifier")

            # (',' type varName)*
            while self.tok.tokenVal() == ',':
                self._eat(",")
                type = self.tok.tokenVal()
                self._parse_type()
                
                self.symbol_table.define(self.tok.tokenVal(), type, "arg")
                self._eat("identifier")
    
    # 'var' type varName (',' varName)* ';'
    def compileVarDec(self):
        self._eat("var")

        # type
        type = self.tok.tokenVal()
        self._parse_type()
        
        # varName
        self.symbol_table.define(self.tok.tokenVal(), type, "var")
        self._eat("identifier")

        # (',' varName)*
        while self.tok.tokenVal() == ',':
            self._eat(',')
            self.symbol_table.define(self.tok.tokenVal(), type, "var")
            self._eat("identifier")
        self._eat(";")
    
    # statements: statement*
    def compileStatements(self):
        # statement: letStatement | ifStatement | whileStatement | doStatement | returnStatement
        while self.tok.tokenVal() in ["let", "if", "while", "do", "return"]:
            if self.tok.tokenVal() == "let":
                self.compileLet()
            elif self.tok.tokenVal() == "if":
                self.compileIf()
            elif self.tok.tokenVal() == "while":
                self.compileWhile()
            elif self.tok.tokenVal() == "do":
                self.compileDo()
            elif self.tok.tokenVal() == "return":
                self.compileReturn()       
    
    # 'do' subroutineCall ';'
    def compileDo(self):
        self._eat("do")

        # subroutineCall: subroutineName '(' expressionList ')' | (className |varName) '.' subroutineName '(' expressionList ')'
        name = self.tok.tokenVal()
        self._eat(name)
        name, nArgs = self._compile_subroutine_call(name)
        self._eat(';')

        self.VM.writeCall(name, nArgs)
        self.VM.writePop("temp", 0)

    # 'let' varName ('[' expression ']')? '=' expression ';'
    def compileLet(self):
        self._eat("let")
       
        # varName
        name = self.tok.tokenVal()
        type, kind, index = self._lookup(name)
        self._eat("identifier")

        # ('[' expression ']')?
        # setting value of array index
        if (self.tok.tokenVal() == '['):
            self.VM.writePush(SEGMENT[kind], index)  # push base address of array
            
            self._eat('[')
            self.compileExpression() # push index (offset)
            self._eat(']')

            self.VM.writeArithmetic("add")  # base address + index offset            
            
            self._eat('=')
            self.compileExpression()
            self._eat(';')

            self.VM.writePop("temp", 0)
            self.VM.writePop("pointer", 1)
            self.VM.writePush("temp", 0)
            self.VM.writePop("that", 0)
            
        else:
            self._eat('=')
            self.compileExpression()
            self._eat(';')
            self.VM.writePop(SEGMENT[kind], index)

    # 'while' '(' expression ')' '{' statements '}'
    def compileWhile(self):
        loop_start = self._label("WHILE_LOOP_START")
        self.VM.writeLabel(loop_start)

        self._eat("while")
        self._eat("(")
        self.compileExpression()
        self._eat(")")
        self._eat("{")
        
        self.VM.writeArithmetic("not")
        loop_end = self._label("WHILE_LOOP_END")
        self.VM.writeIf(loop_end)
        
        self.compileStatements()
        self._eat("}")
        
        self.VM.writeGoto(loop_start)
        self.VM.writeLabel(loop_end)

    # 'return' expression? ';'
    def compileReturn(self):
        self._eat("return")

        if self.tok.tokenVal() == ';':
            self.VM.writePush("constant", 0)
        else:
            self.compileExpression()

        self.VM.writeReturn()
        self._eat(';')

    # 'if' '(' expression ')' '{' statements '}' ('else' '{' statements '}')?
    def compileIf(self):
        self._eat("if")
        self._eat("(")
        self.compileExpression()
        self.VM.writeArithmetic("not")
        self._eat(")")
        self._eat("{")

        else_label = self._label("IF_FALSE")
        self.VM.writeIf(else_label)
        
        self.compileStatements()
        self._eat("}")
        
        if self.tok.tokenVal() == "else":
            ifend_label = self._label("IF_END")
            self.VM.writeGoto(ifend_label)
            self.VM.writeLabel(else_label)
            
            self._eat("else")
            self._eat("{")
            
            self.compileStatements()
            self._eat("}")

            self.VM.writeLabel(ifend_label)

        else:
            self.VM.writeLabel(else_label)

    # term (op term)*
    def compileExpression(self):
        # term
        self.compileTerm()
        
        # (op term)*
        while self.tok.tokenVal() in ['+', '-', '*', '/', '&', '|', '<', '>', '=']:
            # op
            op = self.tok.tokenVal()
            self._eat(op)

            # term
            self.compileTerm()
            
            if op in ['+', '-', '&', '|', '<', '>', '=']:
                self.VM.writeArithmetic(BINARY_ARITHMETIC[op])
            elif op == '*':
                self.VM.writeCall('Math.multiply', 2)
            elif op == '/':
                self.VM.writeCall('Math.divide', 2)

    def _compile_array_access(self, name):
        type, kind, index = self._lookup(name)
        self.VM.writePush(SEGMENT[kind], index)  # push base address of array

        self._eat('[')
        self.compileExpression()    # push index (offset)
        self._eat(']')

        self.VM.writeArithmetic("add")  # base address + index offset

        
        self.VM.writePop("pointer", 1)
        self.VM.writePush("that", 0) 
    
    def _compile_subroutine_call(self, name):
        nArgs = 0
        if self.tok.tokenVal() == '.':
            self._eat('.')
            sub_name = self.tok.tokenVal()
                
            # method call on object
            try:
                type, kind, index = self._lookup(name)
                self.VM.writePush(SEGMENT[kind], index)    # push object
                nArgs += 1    # 1 for implicit "this" argument
                name = type + '.' + sub_name
            
            # class function or constructor call
            except Exception:
                name = name + '.' + sub_name

            self._eat("identifier")

        else:
            self.VM.writePush("pointer", 0)    # push object
            nArgs += 1  #  1 for implicit "this" argument
            name = self.class_name + '.' + name
        
        self._eat("(")
        nArgs += self.compileExpressionList()
        self._eat(")")
        
        return name, nArgs

    # integerConstant | stringConstant | keywordConstant | varName | varName '[' expression ']' | subroutineCall | '(' expression ')' | unaryOp term
    def compileTerm(self):
        term = self.tok.tokenVal()
        
        if self.tok.tokenType() == "integerConstant":
            self.VM.writePush("constant", term)
            self._eat(term)

        elif self.tok.tokenType() == "stringConstant":
            self.VM.writePush("constant", len(term))
            self.VM.writeCall("String.new", 1)
            for char in term:
                self.VM.writePush("constant", ord(char))
                self.VM.writeCall("String.appendChar", 2)
            self._eat(term)

        # KeywordConstant: 'true' | 'false' | 'null' | 'this'
        elif term in ["true", "false", "null", "this"]:
            self._eat(term)
            if term == "true":
                self.VM.writePush("constant", 1)
                self.VM.writeArithmetic("neg")
            elif term == "false":
                self.VM.writePush("constant", 0)
            elif term == "null":
                self.VM.writePush("constant", 0)
            elif term == "this":
                self.VM.writePush("pointer", 0)
        
        elif self.tok.tokenType() == "identifier":
            name = self.tok.tokenVal()
            self._eat("identifier")
            
            # accessing array index
            if self.tok.tokenVal() == '[':
                self._compile_array_access(name)
            
            # subroutineCall
            elif self.tok.tokenVal() in ['.', '(']:
                name, nArgs = self._compile_subroutine_call(name)
                self.VM.writeCall(name, nArgs)
            
            else:
                type, kind, index = self._lookup(name)
                self.VM.writePush(SEGMENT[kind], index)
        
        elif term == '(':
            self._eat('(')
            self.compileExpression()
            self._eat(')')

        # unaryOp
        elif term in ['-', '~']:
            unaryOp = self.tok.tokenVal()
            self._eat(unaryOp)
            self.compileTerm()
            
            if unaryOp == '-':
                self.VM.writeArithmetic("neg")
            elif unaryOp == '~':
                self.VM.writeArithmetic("not")

        else:
            raise Exception(f"Invalid term: {self.tok.tokenVal()}")

    # (expression (',' expression)* )?
    def compileExpressionList(self):
        count = 0
        if self.tok.tokenVal() != ')':
            self.compileExpression()
            count = 1

            while self.tok.tokenVal() == ',':
                self._eat(',')
                self.compileExpression()
                count += 1

        return count

class VMWrite():
    def __init__(self, output_file):
        self.output_file = output_file

    # Segment (CONST, ARG, LOCAL, STATIC, THIS, THAT, POINTER, TEMP), Index (int)
    def writePush(self, segment, index):
        self.output_file.write(f"push {segment} {index}\n")

    def writePop(self, segment, index):
        self.output_file.write(f"pop {segment} {index}\n")

    # command (ADD, SUB, NEG, EQ, GT, LT, AND, OR, NOT)
    def writeArithmetic(self, command):
        assert command in {"add", "sub", "neg", "eq", "gt", "lt", "and", "or", "not"}
        self.output_file.write(f"{command}\n")

    def writeLabel(self, label):
        self.output_file.write(f"label {label}\n")

    def writeGoto(self, label):
        self.output_file.write(f"goto {label}\n")

    def writeIf(self, label):
        self.output_file.write(f"if-goto {label}\n")

    def writeCall(self, name, nArgs):
        self.output_file.write(f"call {name} {nArgs}\n")

    def writeFunction(self, name, nLocals):
        self.output_file.write(f"function {name} {nLocals}\n")

    def writeReturn(self):
        self.output_file.write(f"return\n")

def main():
     # input
    if len(sys.argv) != 2:
        print("Usage: python jack_analyser.py <file.jack or directory>")
        sys.exit(1)

    input_path = sys.argv[1]

    # if input path is a directory
    if os.path.isdir(input_path):
        jack_files = [
            os.path.join(input_path, f)
            for f in os.listdir(input_path)
            if f.endswith(".jack")
        ]
    
    # if input path is a file
    elif input_path.endswith(".jack"):
        jack_files = [input_path]

    else: 
        print("Error: input must be .jack file or directory") 
        sys.exit(1)

    for file in jack_files:
        output_file_path = file.replace(".jack", ".vm")
        
        with open(file, 'r') as input_file, open(output_file_path, 'w') as output_file:    
            tokenizer = Tokenizer(input_file)
            compilationEngine = CompilationEngine(tokenizer, output_file)
            compilationEngine.compileClass()

if __name__ == "__main__":
    main()