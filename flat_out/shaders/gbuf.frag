#version 330 core
// G-buffer for the 2D styles: view-space normal (encoded) and linear depth (0 = background).
in vec3 W,N,C;in vec2 U;in float M;in vec4 L;out vec4 frag;
uniform mat4 view;uniform float isEmissive;
void main(){
 vec3 n=normalize(mat3(view)*normalize(N));
 float d=-(view*vec4(W,1.)).z;
 frag=vec4(n*.5+.5,d+isEmissive*1000.);
}
