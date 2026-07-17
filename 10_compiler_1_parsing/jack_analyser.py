from enum import Enum, auto
import sys, os
import regex as re


KEYWORDS = ['class', 'constructor', 'function', 'method', 'field', 'static', 'var', 'int', 'char', 'boolean', 'void', 'true', 'false', 'null', 'this', 'let', 'do', 'if', 'else', 'while', 'return']
SYMBOLS = ['{', '}', '(', ')', '[', ']', '.', ',', ';', '+', '-', '*', '/', '&', '|', '<', '>', '=', '~']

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

class CompilationEngine:
    def __init__(self, tokenizer, output_file):
        self.tok = tokenizer
        self.tok.advance()
        self.output_file = output_file

    def _eat(self, expected_token):
        if expected_token == "identifier":
            if not self.tok.tokenType() == "identifier":
                raise Exception(f"Unexpected token: {self.tok.tokenVal()}")
        elif expected_token != self.tok.tokenVal():
            raise Exception(f"Unexpected token: {self.tok.tokenVal()}")
        
        self._write_token()
        self.tok.advance()
            
    def _write_token(self):
        token = self.tok.tokenVal()
        if token == '<':
            token = "&lt;"
        elif token == '>':
            token = "&gt;"
        elif token == '&':
            token = "&amp;"

        line = f"<{self.tok.tokenType()}> {token} </{self.tok.tokenType()}>\n"
        self.output_file.write(line)

    # 'class' className '{' classVarDec* subroutineDec* '}'
    def compileClass(self):
        self.output_file.write("<class>\n")
        self._eat("class")
        
        # className
        self._eat("identifier")
        
        self._eat("{")
        
        # classVarDec*
        while self.tok.tokenVal() in ["static", "field"]:
            self.compileClassVarDec()
        
        # subroutineDec*
        while self.tok.tokenVal() in ["constructor", "function", "method"]:
            self.compileSubroutine()
        
        self._eat("}")
        self.output_file.write("</class>\n")

    # ('static' | 'field') type varName (',' varName)* ';'
    def compileClassVarDec(self):
        self.output_file.write("<classVarDec>\n")
        
        # 'static' or 'field'
        self._eat(self.tok.tokenVal())  
        
        # type: 'int' | 'char' | 'boolean' | className
        if self.tok.tokenVal() in ["int", "boolean", "char"]: 
            self._eat(self.tok.tokenVal())
        else:
            self._eat("identifier")

        # varName
        self._eat("identifier")
        
        # (',' varName)*
        while self.tok.tokenVal() == ',':
            self._eat(',')
            self._eat("identifier")
        
        self._eat(";")

        self.output_file.write("</classVarDec>\n")

    # ('constructor' | 'function' | 'method') ('void' | type) subroutineName '(' parameterList ')' subroutineBody
    def compileSubroutine(self):
        self.output_file.write("<subroutineDec>\n")

        # ('constructor' | 'function' | 'method')
        if self.tok.tokenVal() in ["constructor", "function", "method"]:
            self._eat(self.tok.tokenVal())
        else:
            raise Exception(f"Unexpected subroutine: {self.tok.tokenVal()}")
        
        # ('void' | type)
        if self.tok.tokenVal() in ["void", "int", "boolean", "char"]: 
            self._eat(self.tok.tokenVal())
        else:
            self._eat("identifier")

        # subroutineName
        self._eat("identifier")

        self._eat("(") 
        
        # parameterList
        self.compileParameterList() 

        self._eat(")")

        # subroutineBody: '{' varDec* statements '}'
        self.output_file.write("<subroutineBody>\n")
        self._eat("{")

        # varDec*
        while self.tok.tokenVal() == "var":
            self.compileVarDec()

        # statements
        self.compileStatements()

        self._eat("}")
        self.output_file.write("</subroutineBody>\n")
        self.output_file.write("</subroutineDec>\n")

    # ((type varName) (',' type varName)*)?
    def compileParameterList(self):
        self.output_file.write("<parameterList>\n")
        
        if self.tok.tokenVal() != ')':
            # type
            if self.tok.tokenVal() in ["int", "boolean", "char"]: 
                self._eat(self.tok.tokenVal())
            else:
                self._eat("identifier")

            # varName
            self._eat("identifier")

            # (',' type varName)*
            while self.tok.tokenVal() == ',':
                self._eat(",")
                
                if self.tok.tokenVal() in ["int", "boolean", "char"]: 
                    self._eat(self.tok.tokenVal())
                else:
                    self._eat("identifier")
                
                self._eat("identifier") 

        self.output_file.write("</parameterList>\n")
    
    # 'var' type varName (',' varName)* ';'
    def compileVarDec(self):
        self.output_file.write("<varDec>\n")
        self._eat("var")

        # type
        if self.tok.tokenVal() in ["int", "boolean", "char"]: 
            self._eat(self.tok.tokenVal())
        else:
            self._eat("identifier")

        # varName
        self._eat("identifier")

        # (',' varName)*
        while self.tok.tokenVal() == ',':
            self._eat(',')
            self._eat("identifier")

        self._eat(";")
        self.output_file.write("</varDec>\n")
    
    # statements: statement*
    def compileStatements(self):
        self.output_file.write("<statements>\n")
        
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

        self.output_file.write("</statements>\n")       
    
    # 'do' subroutineCall ';'
    def compileDo(self):
        self.output_file.write("<doStatement>\n")
        self._eat("do")

        # subroutineCall: subroutineName '(' expressionList ')' | (className |varName) '.' subroutineName '(' expressionList ')'
        self._eat("identifier")
        if self.tok.tokenVal() == '.':
            self._eat('.')
            self._eat("identifier")
        self._eat("(")
        self.compileExpressionList()
        self._eat(")")

        self._eat(';')

        self.output_file.write("</doStatement>\n")

    # 'let' varName ('[' expression ']')? '=' expression ';'
    def compileLet(self):
        self.output_file.write("<letStatement>\n")

        self._eat("let")
        
        # varName
        self._eat("identifier")

        # ('[' expression ']')?
        if (self.tok.tokenVal() == '['):
            self._eat('[')
            self.compileExpression()
            self._eat(']')

        self._eat('=')
        self.compileExpression()
        self._eat(';')

        self.output_file.write("</letStatement>\n")

    # 'while' '(' expression ')' '{' statements '}'
    def compileWhile(self):
        self.output_file.write("<whileStatement>\n")

        self._eat("while")
        self._eat("(")
        self.compileExpression()
        self._eat(")")
        self._eat("{")
        self.compileStatements()
        self._eat("}")
        
        self.output_file.write("</whileStatement>\n")

    # 'return' expression? ';'
    def compileReturn(self):
        self.output_file.write("<returnStatement>\n")

        self._eat("return")
        if self.tok.tokenVal() != ';':
            self.compileExpression()
        self._eat(';')
        
        self.output_file.write("</returnStatement>\n")

    # 'if' '(' expression ')' '{' statements '}' ('else' '{' statements '}')?
    def compileIf(self):
        self.output_file.write("<ifStatement>\n")

        self._eat("if")
        self._eat("(")
        self.compileExpression()
        self._eat(")")
        self._eat("{")
        self.compileStatements()
        self._eat("}")

        if self.tok.tokenVal() == "else":
            self._eat("else")
            self._eat("{")
            self.compileStatements()
            self._eat("}")

        self.output_file.write("</ifStatement>\n")

    # term (op term)*
    def compileExpression(self):
        self.output_file.write("<expression>\n")

        # term
        self.compileTerm()

        # (op term)*
        while self.tok.tokenVal() in ['+', '-', '*', '/', '&', '|', '<', '>', '=']:
            # op
            self._eat(self.tok.tokenVal())

            # term
            self.compileTerm()

        self.output_file.write("</expression>\n")

    # integerConstant | stringConstant | keywordConstant | varName | varName '[' expression ']' | subroutineCall | '(' expression ')' | unaryOp term
    def compileTerm(self):
        self.output_file.write("<term>\n")

        if self.tok.tokenType() == "integerConstant":
            self._eat(self.tok.tokenVal())

        elif self.tok.tokenType() == "stringConstant":
            self._eat(self.tok.tokenVal())

        # KeywordConstant: 'true' | 'false' | 'null' | 'this'
        elif self.tok.tokenVal() in ["true", "false", "null", "this"]:
             self._eat(self.tok.tokenVal())
        
        elif self.tok.tokenType() == "identifier":
            self._eat("identifier")
            
            # array indexing
            if self.tok.tokenVal() == '[':
                self._eat('[')
                self.compileExpression()
                self._eat(']')
            
            # subroutineCall
            elif self.tok.tokenVal() in ['.', '(']:
                if self.tok.tokenVal() == '.':
                    self._eat('.')
                    self._eat("identifier")
                self._eat("(")
                self.compileExpressionList()
                self._eat(")")
        
        elif self.tok.tokenVal() == '(':
            self._eat('(')
            self.compileExpression()
            self._eat(')')

        # unaryOp
        elif self.tok.tokenVal() in ['-', '~']:
            self._eat(self.tok.tokenVal())
            self.compileTerm()

        else:
            raise Exception(f"Invalid term: {self.tok.tokenVal()}")

        self.output_file.write("</term>\n")

    # (expression (',' expression)* )?
    def compileExpressionList(self):
        self.output_file.write("<expressionList>\n")
        
        if self.tok.tokenVal() != ')':
            self.compileExpression()

            while self.tok.tokenVal() == ',':
                self._eat(',')
                self.compileExpression()

        self.output_file.write("</expressionList>\n")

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
        output_file_path = file.replace(".jack", "1.xml")

        with open(file, 'r') as input_file, open(output_file_path, 'w') as output_file:    
            tokenizer = Tokenizer(input_file)
            compilationEngine = CompilationEngine(tokenizer, output_file)
            compilationEngine.compileClass()

if __name__ == "__main__":
    main()