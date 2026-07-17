from enum import Enum, auto
import sys, os

class CommandType(Enum):
    C_ARITHMETIC = auto()
    C_PUSH = auto()
    C_POP = auto()
    C_LABEL = auto()
    C_GOTO = auto()
    C_IF = auto()
    C_FUNCTION = auto()
    C_RETURN = auto()
    C_CALL = auto()

class Parser:
    def __init__(self, file):
        self.file = file
        self.curr_command = None

    # remove \n, leading and trailing white space, and commments 
    def _clean(self, line):
        return line.strip().split("//", 1)[0]
    
    def hasMoreCommands(self):
        pos = self.file.tell()
        line = self.file.readline()
        self.file.seek(pos)
        return line != ''   # line != EOF

    def advance(self):
        while True:
            line = self.file.readline()

            if not line:
                self.curr_command = None
                return
            
            command = self._clean(line)

            if command != '':
                self.curr_command = command
                return
            
    def commandType(self):
        c = self.curr_command
        if c.startswith("push"):
            return CommandType.C_PUSH
        elif c.startswith("pop"):
            return CommandType.C_POP
        elif c in ("add", "sub", "neg", "eq", "gt", "lt", "and", "or", "not"):
            return CommandType.C_ARITHMETIC
        
    def arg1(self):
        t = self.commandType()
        if t == CommandType.C_POP:
            return "pop"
        elif t == CommandType.C_PUSH:
            return "push"
        elif t == CommandType.C_ARITHMETIC:
            return self.curr_command

    def arg2(self):
        return self.curr_command.split(self.arg1())[1].strip()

class Code:
    def __init__(self, filename):
        self.label_counter = 0
        self.filename = filename

    def arithmetic(self, arg1):
        label_id = self.label_counter
        self.label_counter += 1
        
        match arg1:
            # sum
            case "add":
                return '\n'.join([
                    "@SP",
                    "AM=M-1",
                    "D=M",
                    "A=A-1",
                    "M=D+M"
                ])
            # difference
            case "sub":
                return '\n'.join([
                    "@SP",
                    "AM=M-1",
                    "D=M",
                    "A=A-1",
                    "M=M-D"
                ])
            # negate
            case "neg":
                return '\n'.join([
                    "@SP",
                    "A=M-1",
                    "M=-M"
                ])
            # check equality
            case "eq":
                return '\n'.join([
                    "@SP",
                    "AM=M-1",
                    "D=M",
                    "A=A-1",
                    "D=D-M",
                    f"@TRUE{label_id}",
                    "D;JEQ",
                    "@SP",
                    "A=M-1",
                    "M=0",
                    f"@END{label_id}",
                    "0;JMP",
                    f"(TRUE{label_id})",
                    "@SP",
                    "A=M-1",
                    "M=-1",
                    f"(END{label_id})"
                ])
            # greater than
            case "gt":
                return '\n'.join([
                    "@SP",
                    "AM=M-1",
                    "D=M",
                    "A=A-1",
                    "D=D-M",
                    f"@TRUE{label_id}",
                    "D;JLT",
                    "@SP",
                    "A=M-1",
                    "M=0",
                    f"@END{label_id}",
                    "0;JMP",
                    f"(TRUE{label_id})",
                    "@SP",
                    "A=M-1",
                    "M=-1",
                    f"(END{label_id})"
                ])
            # less than
            case "lt":
                return '\n'.join([
                    "@SP",
                    "AM=M-1",
                    "D=M",
                    "A=A-1",
                    "D=D-M",
                    f"@TRUE{label_id}",
                    "D;JGT",
                    "@SP",
                    "A=M-1",
                    "M=0",
                    f"@END{label_id}",
                    "0;JMP",
                    f"(TRUE{label_id})",
                    "@SP",
                    "A=M-1",
                    "M=-1",
                    f"(END{label_id})"
                ])
            # bit-wise and
            case "and":
                return '\n'.join([
                    "@SP",
                    "AM=M-1",
                    "D=M",
                    "A=A-1",
                    "M=D&M"
                ])
            # bit-wise or
            case "or":
                return '\n'.join([
                    "@SP",
                    "AM=M-1",
                    "D=M",
                    "A=A-1",
                    "M=D|M"
                ])
            # bit-wise not
            case "not":
                return '\n'.join([
                    "@SP",
                    "A=M-1",
                    "M=!M"
                ])

            
    def pushPop(self, arg1, arg2):
        segment = arg2.split()[0]
        i = int(arg2.split()[1])
        
        segment_table = {
                "local":    "LCL",
                "argument": "ARG",
                "this":     "THIS",
                "that":     "THAT",     
            }
        
        if arg1 == "push":
            load=[]
            if segment == "constant":
                load = [
                    f"@{i}",
                    "D=A"
                ]

            elif segment in ("local", "argument", "this", "that"):
                base = segment_table[segment]
                load = [
                    f"@{i}",
                    "D=A",
                    f"@{base}",
                    "A=D+M",
                    "D=M"
                ]

            elif segment == "temp":
                load = [
                    f"@{5+i}",
                    "D=M"
                ]

            elif segment == "pointer":
                load = [
                    f"@{i+3}",
                    "D=M"
                ]

            elif segment == "static":
                
                load = [
                    f"@{self.filename}.{i}",
                    f"D=M"
                ]

            push = [
                    "@SP",
                    "A=M",
                    "M=D",
                    "@SP",
                    "M=M+1"
                ]
            
            asm_code = '\n'.join(load + push)

        elif arg1 == "pop":
            asm_code = []

            if segment == "temp":
                asm_code = [
                    "@SP",
                    "AM=M-1",
                    "D=M",
                    f"@{5+i}",
                    "M=D",          
                ]
            elif segment in ("local", "argument", "this", "that"):
                base = segment_table[segment]
                asm_code = [
                    f"@{i}",
                    "D=A",
                    f"@{base}",
                    "D=D+M",
                    "@R13",
                    "M=D",
                    "@SP",
                    "AM=M-1",
                    "D=M",
                    "@R13",
                    "A=M",
                    "M=D"
                ]
            elif segment == "pointer":
                asm_code = [
                    "@SP",
                    "AM=M-1",
                    "D=M",
                    f"@{3+i}",
                    "M=D"
                ]
            elif segment == "static":
                asm_code = [
                    "@SP",
                    "AM=M-1",
                    "D=M",
                    f"@{self.filename}.{i}",
                    "M=D"
                ]

            asm_code = '\n'.join(asm_code)

        return asm_code

def main():
    # input
    if len(sys.argv) != 2:
        print("Usage: python assembler.py <file.vm>")
        sys.exit(1)

    src_file = sys.argv[1]

    if not src_file.endswith(".vm"):
        print("Error: input file must end with .vm")
        sys.exit(1)

    dest_file = src_file.replace(".vm", ".asm")
    filename = os.path.basename(src_file).replace(".vm", "")
    
    code = Code(filename)
    
    with open(src_file, 'r') as src, open(dest_file, 'w') as dest:    
        parser = Parser(src) 
        while parser.hasMoreCommands():
            parser.advance()
            dest.write('// ' + parser.curr_command + '\n')
            if parser.commandType() == CommandType.C_PUSH or parser.commandType() == CommandType.C_POP:
                dest.write(code.pushPop(parser.arg1(), parser.arg2()) + '\n\n')
            elif parser.commandType() == CommandType.C_ARITHMETIC:
                dest.write(code.arithmetic(parser.arg1()) + '\n\n')

if __name__ == "__main__":
    main()

