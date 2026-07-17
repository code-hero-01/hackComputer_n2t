from enum import Enum, auto
import sys, os
import re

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
        return line.split("//", 1)[0].strip()
    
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
        c = self.curr_command.split()[0].strip()
      
        if c == "push":
            return CommandType.C_PUSH
        elif c == "pop":
            return CommandType.C_POP
        elif c == "label":
            return CommandType.C_LABEL
        elif c == "if-goto":
            return CommandType.C_IF
        elif c == "goto":
            return CommandType.C_GOTO
        elif c in ("add", "sub", "neg", "eq", "gt", "lt", "and", "or", "not"):
            return CommandType.C_ARITHMETIC
        elif c == "function":
            return CommandType.C_FUNCTION
        elif c == "call":
            return CommandType.C_CALL
        elif c == "return":
            return CommandType.C_RETURN
        else:
            raise ValueError(f"Unknown command: {c}")
        
    def arg1(self):
        t = self.commandType()
        
        if t == CommandType.C_ARITHMETIC:
            return self.curr_command

        return self.curr_command.split()[1]

    def arg2(self):
        return self.curr_command.split()[2]

class Code:
    def __init__(self):
        self.label_counter = 0
        self.curr_function = ''

    def init(self):
        return '\n'.join(
            [
                # initialize SP to 256
                "@256",
                "D=A",
                "@SP",
                "M=D",
                "\n",
            ]            
        ) + self.call("Sys.init", 0)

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
                    # pop top two elements and take their difference to check if they're equal
                    "@SP",
                    "AM=M-1",
                    "D=M",
                    "A=A-1",
                    "D=D-M",
                    
                    # jump to true case if equal
                    f"@TRUE{label_id}",
                    "D;JEQ",
                    
                    # if not equal, push 0 to stack and jump to end
                    "@SP",
                    "A=M-1",
                    "M=0",
                    f"@END{label_id}",
                    "0;JMP",
                    
                    # if equal, push -1 to stack
                    f"(TRUE{label_id})",
                    "@SP",
                    "A=M-1",
                    "M=-1",
                    
                    f"(END{label_id})"
                ])
            
            # greater than
            case "gt":
                return '\n'.join([
                    # pop top two elements from stackc and take their difference 
                    "@SP",
                    "AM=M-1",
                    "D=M",
                    "A=A-1",
                    "D=D-M",
                    
                    # jump to true label if greater
                    f"@TRUE{label_id}",
                    "D;JLT",
                    
                    # if not greater, push 0 to stack and jump to end
                    "@SP",
                    "A=M-1",
                    "M=0",
                    f"@END{label_id}",
                    "0;JMP",
                    
                    # if greater, push -1 to stack
                    f"(TRUE{label_id})",
                    "@SP",
                    "A=M-1",
                    "M=-1",
                    
                    f"(END{label_id})"
                ])
            
            # less than
            case "lt":
                return '\n'.join([
                    # pop top two elements and take their difference 
                    "@SP",
                    "AM=M-1",
                    "D=M",
                    "A=A-1",
                    "D=D-M",
                    
                    # jump to true label if less than
                    f"@TRUE{label_id}",
                    "D;JGT",
                    
                    # if not less than, push 0 to stack and jump to end
                    "@SP",
                    "A=M-1",
                    "M=0",
                    f"@END{label_id}",
                    "0;JMP",
                    
                    # if less than, push -1 to stack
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
        
    def pushPop(self, t, arg1, arg2, filename):
        segment = arg1
        i = int(arg2)
        
        segment_table = {
                "local":    "LCL",
                "argument": "ARG",
                "this":     "THIS",
                "that":     "THAT",     
            }
        
        if t == CommandType.C_PUSH:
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
                    # push to R3 or R4 (THIS or THAT)
                    f"@{i+3}",
                    "D=M"
                ]

            elif segment == "static":
                
                load = [
                    f"@{filename}.{i}",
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

        elif t == CommandType.C_POP:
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
                    # obtain address of destination register and store in R13
                    f"@{i}",
                    "D=A",
                    f"@{base}",
                    "D=D+M",
                    "@R13",
                    "M=D",
                    
                    # pop element from stack
                    "@SP",
                    "AM=M-1",
                    "D=M",
                    
                    # go to destination and store popped element
                    "@R13",
                    "A=M",
                    "M=D"
                ]

            elif segment == "pointer":
                asm_code = [
                    "@SP",
                    "AM=M-1",
                    "D=M",
                    
                    # store in R3 or R4 (THIS or THAT)
                    f"@{3+i}",
                    "M=D"
                ]

            elif segment == "static":
                asm_code = [
                    "@SP",
                    "AM=M-1",
                    "D=M",
                    f"@{filename}.{i}",
                    "M=D"
                ]

            asm_code = '\n'.join(asm_code)

        return asm_code

    def label(self, arg1):
        return f"({self.curr_function}${arg1})"

    def goto(self, arg1):
        return '\n'.join([
            # unconfitionally jump to specified label
            f"@{self.curr_function}${arg1}",
            "0;JMP"
        ])

    def if_goto(self, arg1):
        return '\n'.join([
            "@SP",
            "AM=M-1",
            "D=M",
            
            # if value popped from stack top is not equal to 0, jump to specified label
            f"@{self.curr_function}${arg1}",
            "D;JNE"
        ])

    def function(self, arg1, arg2):
        self.curr_function = arg1
        
        label_id = self.label_counter
        self.label_counter += 1
        
        # declate function label and initialize local variables to 0
        return '\n'.join(
            [
                # (function_name) label
                f"({arg1})",
                
                # R13 stores number of local variables
                f"@{arg2}",
                "D=A",
                "@R13",
                "M=D",
                
                # loop to initialize local variables to 0
                f"(LOOP{label_id})",
                # if R13 = 0, break loop
                "@R13",
                "D=M",
                f"@END{label_id}",
                "D;JEQ",
                
                # initialize 0
                "@SP",
                "A=M",
                "M=0",
                "@SP",
                "M=M+1",

                # decriment R13
                "@R13",
                "M=M-1",

                f"@LOOP{label_id}",
                "0;JMP",
                
                f"(END{label_id})"
            ]
        )    

    def call(self, arg1, arg2):
        label_id = self.label_counter
        self.label_counter += 1
        
        return '\n'.join(
            [
                # push return address
                f"@RETURN{label_id}",
                "D=A",
                "@SP",
                "A=M",
                "M=D",
                "@SP",
                "M=M+1",
                
                # push LCL
                "@LCL",
                "D=M",
                "@SP",
                "A=M",
                "M=D",
                "@SP",
                "M=M+1",

                # push ARG
                "@ARG",
                "D=M",
                "@SP",
                "A=M",
                "M=D",
                "@SP",
                "M=M+1",

                # push THIS
                "@THIS",
                "D=M",
                "@SP",
                "A=M",
                "M=D",
                "@SP",
                "M=M+1",

                # push THAT
                "@THAT",
                "D=M",
                "@SP",
                "A=M",
                "M=D",
                "@SP",
                "M=M+1",

                # reposition ARG -> ARG = SP-n-5 
                "@SP",
                "D=M",
                f"@{arg2}",
                "D=D-A",
                "@5",
                "D=D-A",
                "@ARG",
                "M=D",

                # reposition LCL
                "@SP",
                "D=M",
                "@LCL",
                "M=D",

                # transfer control to called function
                f"@{arg1}",
                "0;JMP",

                # return address label
                f"(RETURN{label_id})"
            ]
        )
    
    def return_function(self):
        return '\n'.join(
            [
                # store LCL in a temp variable FRAME
                "@LCL",
                "D=M",
                "@FRAME",
                "M=D",

                # store return address in a temp variable RET -> RET = *(FRAME-5) 
                "@FRAME",
                "D=M",
                "@5",
                "A=D-A",
                "D=M",
                "@RET",
                "M=D",

                # reposition return value for the caller -> *ARG = pop()
                "@SP",
                "AM=M-1",
                "D=M",
                "@ARG",
                "A=M",
                "M=D",

                # restore SP of the caller -> SP = ARG+1
                "@ARG",
                "D=M",
                "D=D+1",
                "@SP",
                "M=D",

                # restore THAT of the caller -> THAT = *(FRAME - 1)
                "@FRAME",
                "D=M",
                "@1",
                "A=D-A",
                "D=M",
                "@THAT",
                "M=D",

                # restore THIS of the caller -> THIS = *(FRAME - 2)
                "@FRAME",
                "D=M",
                "@2",
                "A=D-A",
                "D=M",
                "@THIS",
                "M=D",
                
                # restore ARG of the caller -> ARG = *(FRAME - 3)
                "@FRAME",
                "D=M",
                "@3",
                "A=D-A",
                "D=M",
                "@ARG",
                "M=D",

                # restore LCL of the caller -> LCL = *(FRAME - 4)
                "@FRAME",
                "D=M",
                "@4",
                "A=D-A",
                "D=M",
                "@LCL",
                "M=D",
                
                # goto RET
                "@RET",
                "A=M",
                "0;JMP"
            ]
        )

def main():
    # input
    if len(sys.argv) != 2:
        print("Usage: python assembler.py <file.vm or directory>")
        sys.exit(1)

    input_path = sys.argv[1]

    # if input path is a directory
    if os.path.isdir(input_path):
        vm_files = [
            os.path.join(input_path, f)
            for f in os.listdir(input_path)
            if f.endswith(".vm")
        ]

        output_file = os.path.join(
            input_path,
            os.path.basename(input_path) + ".asm"
        )

    # if input path is a file
    elif input_path.endswith(".vm"):
        vm_files = [input_path]
        output_file = input_path.replace(".vm", ".asm")

    else: 
        print("Error: input must be .vm file or directory") 
        sys.exit(1)

    with open(output_file, 'w') as dest:
        code = Code()
        dest.write(code.init() + "\n\n") 

        for file in vm_files:
            filename = os.path.basename(file).replace(".vm", "")    
            
            with open(file, 'r') as src:    
                parser = Parser(src)

                while parser.hasMoreCommands():
                    parser.advance()
                    if parser.curr_command is None:
                        break
                    
                    dest.write('// ' + parser.curr_command + '\n')
                    t = parser.commandType()
                    if t == CommandType.C_PUSH or t == CommandType.C_POP:
                        asm_code = code.pushPop(t, parser.arg1(), parser.arg2(), filename)
                    elif t == CommandType.C_ARITHMETIC:
                        asm_code = code.arithmetic(parser.arg1())
                    elif t == CommandType.C_LABEL:
                        asm_code = code.label(parser.arg1()) 
                    elif t == CommandType.C_GOTO:
                        asm_code = code.goto(parser.arg1()) 
                    elif t == CommandType.C_IF:
                        asm_code = code.if_goto(parser.arg1()) 
                    elif t == CommandType.C_FUNCTION:
                        asm_code = code.function(parser.arg1(), parser.arg2()) 
                    elif t == CommandType.C_CALL:
                        asm_code = code.call(parser.arg1(), parser.arg2()) 
                    elif t == CommandType.C_RETURN:
                        asm_code = code.return_function() 

                    dest.write(asm_code + "\n\n")

if __name__ == "__main__":
    main()

