# baseline 自测样例

## baseline 1：正确语法快测（7 行）

各份分别作为完整的 testfile.txt 使用。第一份检查函数调用、数组、运算、循环和 if-else。

```c
int f(int x){return x+1;}
int main(){
    int a[2]={1,2},i=0;
    while(i<2){a[i]=f(a[i]);i=i+1;}
    if(a[0]==2)printf("%d\n",a[1]);else;
    return 0;
}//x
```

预期：无 error.txt，生成 parser.txt，末尾为 <CompUnit>。

## baseline 2：错误恢复快测（7 行）

从 int main 算第 1 行，保持下面的换行，不额外加空行。

```c
int main(){
    int a[2]
    a[0=1;
    if(1;
    if(1 & 0);
    return 0;
}//x
```

预期 error.txt 恰好为：

```text
2 i
3 k
4 j
5 a
```

第 2 行缺分号，第 3 行缺右中括号，第 4 行缺右小括号，第 5 行是单个 &。最终 return 仍应被解析，旧 parser.txt 应被删除。

末行 //x 后不按回车，可同时检查“末行注释且无结尾换行”。两份输入保存在 baseline_samples/01_valid.sy 和 02_errors.sy。


<!-- pagebreak -->

## baseline 3：完整正确回归（长样例）

检查全局／局部声明、const／static、三类函数返回值、空／多实参、数组形参、字符串、强转、运算优先级、嵌套 if、循环、switch、break／continue 和空语句块。

```c
const int N=3,K=2,C[3]={1,2,3};
const char NL='\n',WORD[3]="ok";
int g,data[3]={3,2,1};
char text[3]="hi";
int one(){return 1;}
char pick(char s[],int i){return s[i];}
int add(int x,int y,int z){return x+y+z;}
void show(int a[],char c,int n){
    static int calls=0;
    calls=calls+1;
    printf("%d %c %s\n",a[0]+n,c,WORD);
    return;
}
int sum(int a[],int n){
    int i=0,s=0;
    while(i<n){
        if(i==1){i=i+1;continue;}
        s=s+a[i];i=i+1;
    }
    return s;
}
int main(){
    static int cache[2]={};
    int a[N]={1,2,3},i=0,x;
    char c='A',local[3]="xy";
    x=+one()+add(1,2,3)*2-8/2%3;
    x=x+sum(a,N);
    c=pick(local,0);
    g=(int)c;c=(char)65;
    if(!x||x>=1&&x<=99&&x!=2&&x>0&&x<100)show(a,c,x);
    else;
    if(x==0)if(g==65);else;
    {int x=7;printf("%d\n",x);}
    while(i<N){
        switch(a[i]){
            case 1:cache[0]=cache[0]+1;break;
            case 2:;
            default:break;
        }
        i=i+1;
    }
    switch(c){case 'A':;case 'B':;default:;}
    switch(x){}
    while(0){break;}
    x=x- -1;
    one();{};
    return 0;
}// EOF comment, no final newline
```

预期：无 error.txt，生成 parser.txt，末尾为 <CompUnit>。输入保存在 baseline_samples/03_full_valid.sy。
