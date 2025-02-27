# Required Animation Techniques 

## Color Change
* If we want to change the color of something such as emitting light or others, then we need to add keyframe in the **Color** input value in the shader.
* Keep the cursor in the **Color** value and press **I** to add the keyframe. 

## Making Objects Visible and Invisible
* Sometimes, we want some objects to be invisible at the initial position, but we want that to be visible at a particular timeframe. 
* We need to add a **Transparent BSDF** along with the base shader material of the object.
* We need to pass both the shaders through a **Mix Shader** & play with the **Fac** value for the desired outcome. 
* If the base shader is connected 1st, and the transparent at 2nd, then the **Fac** value **0.00** will make the object visible and **1.00** will make it invisible.
* We can do it in vice-versa.

## 

## Objet Handler Circle
* Sometimes we don't want to add bones instead of that we can add big circles at the midst of the object.
* Selecting the mesh part, go to **Edit mode**, add a circle there. Place it in the desired position. 
* The circle should be enough bigger than the mesh that it stands out in the screen.
* We can use those to perform any kind of transformation in the object and animate it.


